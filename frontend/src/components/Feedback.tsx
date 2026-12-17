import React from "react";
import { AlertTriangle, CheckCircle2, Info, X } from "lucide-react";

export interface ToastMessage {
  id: string;
  type: "success" | "error" | "info";
  title: string;
  detail?: string;
}

export const ToastContainer: React.FC<{
  toasts: ToastMessage[];
  onDismiss: (id: string) => void;
}> = ({ toasts, onDismiss }) => {
  if (toasts.length === 0) return null;
  return (
    <div className="fixed top-20 right-4 z-50 flex flex-col gap-2 max-w-sm w-full pointer-events-none">
      {toasts.map((t) => (
        <div
          key={t.id}
          className="pointer-events-auto flex items-start gap-2.5 p-3.5 rounded-xl bg-[#20212D] border border-[#2E3042] shadow-2xl"
        >
          {t.type === "success" && <CheckCircle2 className="w-4 h-4 text-[#C9B8E8] mt-0.5 shrink-0" />}
          {t.type === "error" && <AlertTriangle className="w-4 h-4 text-[#D97985] mt-0.5 shrink-0" />}
          {t.type === "info" && <Info className="w-4 h-4 text-[#F2C6D2] mt-0.5 shrink-0" />}
          <div className="flex-1 min-w-0">
            <p className="text-xs font-semibold text-[#F5EBDD]">{t.title}</p>
            {t.detail && <p className="text-[11px] text-[#AFA9C4] mt-0.5 break-words">{t.detail}</p>}
          </div>
          <button
            onClick={() => onDismiss(t.id)}
            className="text-[#AFA9C4] hover:text-[#F5EBDD]"
            aria-label="Dismiss notification"
          >
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      ))}
    </div>
  );
};

export const ConfirmDialog: React.FC<{
  open: boolean;
  title: string;
  description: string;
  confirmLabel?: string;
  onConfirm: () => void;
  onCancel: () => void;
}> = ({ open, title, description, confirmLabel = "Confirm", onConfirm, onCancel }) => {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#151622]/80 backdrop-blur-sm p-4">
      <div className="w-full max-w-md rounded-2xl bg-[#20212D] border border-[#2E3042] p-6 shadow-2xl">
        <h3 className="text-base font-semibold text-[#F5EBDD]">{title}</h3>
        <p className="text-xs text-[#AFA9C4] mt-2 leading-relaxed">{description}</p>
        <div className="flex justify-end gap-2.5 mt-5">
          <button
            onClick={onCancel}
            className="px-4 py-2 rounded-lg text-xs font-medium bg-[#151622] hover:bg-[#272836] text-[#F5EBDD] border border-[#2E3042]"
          >
            Cancel
          </button>
          <button
            onClick={onConfirm}
            className="px-4 py-2 rounded-lg text-xs font-semibold bg-[#C9B8E8] hover:bg-[#F2C6D2] text-[#151622] transition-colors"
          >
            {confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
};
