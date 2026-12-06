import { X } from "lucide-react";

interface ErrorToastProps {
  message: string;
  onDismiss: () => void;
}

export function ErrorToast({ message, onDismiss }: ErrorToastProps) {
  return (
    <div
      className="fixed inset-x-4 top-4 z-50 mx-auto flex max-w-lg items-start justify-between gap-4 rounded-md border border-line bg-white p-4 text-sm text-ink shadow-lg"
      data-testid="error-toast"
      role="alert"
    >
      <p>{message}</p>
      <button
        aria-label="Dismiss error"
        className="grid min-h-11 min-w-11 shrink-0 place-items-center rounded hover:bg-[#f0f0ee]"
        onClick={onDismiss}
        type="button"
      >
        <X aria-hidden="true" size={18} />
      </button>
    </div>
  );
}
