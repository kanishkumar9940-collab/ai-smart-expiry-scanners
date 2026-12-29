interface Props {
  onFile: (file: File) => void;
}

export function ImageUpload({ onFile }: Props) {
  return (
    <label
      title="Upload Document"
      className="inline-flex min-h-11 cursor-pointer items-center justify-center gap-2 rounded-lg bg-primary px-4 text-white"
    >
      <svg viewBox="0 0 24 24" aria-hidden="true" className="h-5 w-5 fill-current">
        <path d="M11 16h2V8h3l-4-4-4 4h3v8Zm-5 4h12v-2H6v2Zm0-4H4v6h16v-6h-2v4H6v-4Z" />
      </svg>
      Upload Document
      <input
        className="sr-only"
        type="file"
        accept="*/*"
        aria-label="Upload file"
        onChange={(event) => {
          const file = event.target.files?.[0];
          if (file) onFile(file);
          event.currentTarget.value = "";
        }}
      />
    </label>
  );
}

