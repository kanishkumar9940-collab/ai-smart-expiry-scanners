interface Props {
  onFile: (file: File) => void;
}

export function CameraCapture({ onFile }: Props) {
  return (
    <label className="flex min-h-11 cursor-pointer items-center justify-center rounded-lg bg-primary px-4 text-white">
      Take a photo
      <input
        className="sr-only"
        type="file"
        accept="image/jpeg,image/png,image/webp"
        capture="environment"
        onChange={(event) => {
          const file = event.target.files?.[0];
          if (file) onFile(file);
        }}
      />
    </label>
  );
}

