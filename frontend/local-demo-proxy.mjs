import { Buffer } from "node:buffer";
import { createReadStream, readFileSync } from "node:fs";
import { stat } from "node:fs/promises";
import { createServer as createHttpServer, request as createHttpRequest } from "node:http";
import { createServer as createHttpsServer } from "node:https";
import { dirname, extname, isAbsolute, relative, resolve, sep } from "node:path";
import process from "node:process";
import { URL, fileURLToPath } from "node:url";

const host = "127.0.0.1";
const backendHost = "127.0.0.1";
const backendPort = 8011;
const httpPort = Number(process.env.LOCAL_PROXY_HTTP_PORT || 5174);
const httpsPort = Number(process.env.LOCAL_PROXY_HTTPS_PORT || 5173);
const pfxPath = process.env.LOCAL_HTTPS_PFX;
const passphrase = process.env.LOCAL_HTTPS_PASSPHRASE;
const staticRoot = resolve(dirname(fileURLToPath(import.meta.url)), "dist");

if (!pfxPath || !passphrase) {
  throw new Error("LOCAL_HTTPS_PFX and LOCAL_HTTPS_PASSPHRASE are required.");
}
if (
  !Number.isInteger(httpPort) ||
  !Number.isInteger(httpsPort) ||
  httpPort < 1 ||
  httpPort > 65535 ||
  httpsPort < 1 ||
  httpsPort > 65535 ||
  httpPort === httpsPort
) {
  throw new Error("Local proxy ports must be distinct valid TCP ports.");
}

const pfx = readFileSync(pfxPath);
const mimeTypes = new Map([
  [".css", "text/css; charset=utf-8"],
  [".html", "text/html; charset=utf-8"],
  [".ico", "image/x-icon"],
  [".js", "text/javascript; charset=utf-8"],
  [".json", "application/json; charset=utf-8"],
  [".png", "image/png"],
  [".svg", "image/svg+xml"],
  [".txt", "text/plain; charset=utf-8"],
  [".webmanifest", "application/manifest+json"],
  [".webp", "image/webp"],
  [".woff2", "font/woff2"],
]);
const hopByHopHeaders = [
  "connection",
  "keep-alive",
  "proxy-authenticate",
  "proxy-authorization",
  "proxy-connection",
  "te",
  "trailer",
  "transfer-encoding",
  "upgrade",
];

function setSecurityHeaders(response) {
  response.setHeader("X-Content-Type-Options", "nosniff");
  response.setHeader("X-Frame-Options", "DENY");
  response.setHeader("Referrer-Policy", "strict-origin-when-cross-origin");
  response.setHeader("Permissions-Policy", "camera=(self), geolocation=(), microphone=(self)");
  response.setHeader(
    "Content-Security-Policy",
    "default-src 'self'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'; img-src 'self' data: blob:; media-src 'self' blob:; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; worker-src 'self' blob:",
  );
}

function send(response, status, message) {
  setSecurityHeaders(response);
  response.writeHead(status, {
    "Cache-Control": "no-store",
    "Content-Length": Buffer.byteLength(message),
    "Content-Type": "text/plain; charset=utf-8",
  });
  response.end(message);
}

function logSafeError(error) {
  const code =
    typeof error?.code === "string" && /^[A-Z0-9_]+$/.test(error.code)
      ? error.code
      : "INTERNAL_ERROR";
  process.stderr.write(`Local proxy internal error (${code}).\n`);
}

function getAllowedHost(request) {
  const value = request.headers.host;
  if (!value) return null;

  try {
    const parsed = new URL(`http://${value}`);
    const hostname = parsed.hostname.toLowerCase();
    return hostname === "localhost" || hostname === "127.0.0.1"
      ? hostname
      : null;
  } catch {
    return null;
  }
}

function getForwardedProtocol(request) {
  const forwarded = request.headers["x-forwarded-proto"];
  if (typeof forwarded === "string") {
    const first = forwarded.split(",", 1)[0].trim().toLowerCase();
    if (first === "http" || first === "https") return first;
  }

  const visitor = request.headers["cf-visitor"];
  if (typeof visitor === "string") {
    try {
      const scheme = JSON.parse(visitor).scheme;
      if (scheme === "http" || scheme === "https") return scheme;
    } catch {
      return request.socket.encrypted ? "https" : "http";
    }
  }

  return request.socket.encrypted ? "https" : "http";
}

function proxyApi(request, response) {
  const headers = { ...request.headers };
  for (const name of hopByHopHeaders) delete headers[name];
  headers.host = `${backendHost}:${backendPort}`;
  headers["x-forwarded-for"] = request.socket.remoteAddress || host;
  headers["x-forwarded-host"] = request.headers.host;
  headers["x-forwarded-proto"] = getForwardedProtocol(request);

  const upstream = createHttpRequest(
    {
      hostname: backendHost,
      port: backendPort,
      method: request.method,
      path: request.url,
      headers,
    },
    (upstreamResponse) => {
      setSecurityHeaders(response);
      for (const [name, value] of Object.entries(upstreamResponse.headers)) {
        if (value !== undefined) response.setHeader(name, value);
      }
      response.writeHead(upstreamResponse.statusCode || 502);
      upstreamResponse.pipe(response);
    },
  );

  upstream.on("error", (error) => {
    logSafeError(error);
    if (!response.headersSent) {
      send(response, 502, "Local API is unavailable.");
    } else {
      response.destroy();
    }
  });
  request.on("aborted", () => upstream.destroy());
  request.pipe(upstream);
}

async function serveStatic(request, response, pathname) {
  if (request.method !== "GET" && request.method !== "HEAD") {
    send(response, 405, "Method not allowed.");
    return;
  }

  let decodedPath;
  try {
    decodedPath = decodeURIComponent(pathname);
  } catch {
    send(response, 400, "Invalid path.");
    return;
  }
  if (decodedPath.includes("\\") || decodedPath.includes("\0")) {
    send(response, 400, "Invalid path.");
    return;
  }

  let filePath = resolve(staticRoot, `.${decodedPath}`);
  const pathFromRoot = relative(staticRoot, filePath);
  if (
    pathFromRoot === ".." ||
    pathFromRoot.startsWith(`..${sep}`) ||
    isAbsolute(pathFromRoot)
  ) {
    send(response, 403, "Forbidden.");
    return;
  }

  let fileInfo;
  try {
    fileInfo = await stat(filePath);
    if (fileInfo.isDirectory()) {
      filePath = resolve(filePath, "index.html");
      fileInfo = await stat(filePath);
    }
  } catch (error) {
    if (error.code !== "ENOENT" && error.code !== "ENOTDIR") {
      logSafeError(error);
      send(response, 500, "Static file could not be read.");
      return;
    }
    if (request.headers.accept?.includes("text/html")) {
      filePath = resolve(staticRoot, "index.html");
      try {
        fileInfo = await stat(filePath);
      } catch (error) {
        logSafeError(error);
        send(response, 500, "Production frontend is unavailable.");
        return;
      }
    } else {
      send(response, 404, "Not found.");
      return;
    }
  }

  if (!fileInfo.isFile()) {
    send(response, 404, "Not found.");
    return;
  }
  setSecurityHeaders(response);
  response.setHeader(
    "Cache-Control",
    filePath.endsWith("index.html") ? "no-store" : "public, max-age=300",
  );
  response.setHeader(
    "Content-Type",
    mimeTypes.get(extname(filePath).toLowerCase()) || "application/octet-stream",
  );
  response.setHeader("Content-Length", fileInfo.size);
  response.writeHead(200);
  if (request.method === "HEAD") {
    response.end();
    return;
  }
  const stream = createReadStream(filePath);
  stream.on("error", (error) => {
    logSafeError(error);
    response.destroy();
  });
  stream.pipe(response);
}

async function handleRequest(request, response) {
  const requestHost = getAllowedHost(request);
  if (!requestHost) {
    send(response, 400, "Untrusted host.");
    return;
  }
  if (!request.url?.startsWith("/") || request.url.startsWith("//")) {
    send(response, 400, "Invalid request target.");
    return;
  }

  let url;
  try {
    url = new URL(request.url, "http://localhost");
  } catch {
    send(response, 400, "Invalid request target.");
    return;
  }
  if (url.pathname === "/api/v1" || url.pathname.startsWith("/api/v1/")) {
    proxyApi(request, response);
    return;
  }
  if (url.pathname === "/api" || url.pathname.startsWith("/api/")) {
    send(response, 404, "API route not found.");
    return;
  }
  await serveStatic(request, response, url.pathname);
}

function listen(server, port) {
  return new Promise((resolveListen, rejectListen) => {
    const onError = (error) => rejectListen(error);
    server.once("error", onError);
    server.listen(port, host, () => {
      server.removeListener("error", onError);
      resolveListen();
    });
  });
}

const httpServer = createHttpServer((request, response) => {
  void handleRequest(request, response).catch((error) => {
    logSafeError(error);
    if (!response.headersSent) send(response, 500, "Request could not be completed.");
    else response.destroy();
  });
});
const httpsServer = createHttpsServer(
  { pfx, passphrase },
  (request, response) => {
    void handleRequest(request, response).catch((error) => {
      logSafeError(error);
      if (!response.headersSent) send(response, 500, "Request could not be completed.");
      else response.destroy();
    });
  },
);

try {
  await Promise.all([listen(httpServer, httpPort), listen(httpsServer, httpsPort)]);
} catch (error) {
  httpServer.close();
  httpsServer.close();
  throw new Error(
    `Could not start the loopback proxy: ${error.code || "startup error"}`,
    { cause: error },
  );
}

process.stdout.write(`Local demo proxy ready at https://localhost:${httpsPort}\n`);
process.stdout.write(
  `Loopback HTTP origin reserved for tunnel approval at http://127.0.0.1:${httpPort}\n`,
);
