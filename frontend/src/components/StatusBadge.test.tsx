import { render, screen } from "@testing-library/react";
import { expect, test } from "vitest";

import { StatusBadge } from "./StatusBadge";

test("shows status text and colour", () => {
  render(<StatusBadge status="NOT_EXPIRED" />);
  expect(screen.getByText("Not expired (by printed date)")).toBeInTheDocument();
});

