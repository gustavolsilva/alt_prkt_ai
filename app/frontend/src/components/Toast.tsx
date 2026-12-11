import { AnimatePresence, motion } from "framer-motion";
import { AlertCircle, CheckCircle2, Info } from "lucide-react";

export interface ToastItem {
  id: number;
  message: string;
  tone: "success" | "error" | "info";
}

export function ToastContainer({ toasts }: { toasts: ToastItem[] }) {
  return (
    <div className="fixed bottom-5 right-5 z-50 flex flex-col gap-2 max-w-sm pointer-events-none">
      <AnimatePresence>
        {toasts.map((toast) => {
          const Icon =
            toast.tone === "success"
              ? CheckCircle2
              : toast.tone === "error"
                ? AlertCircle
                : Info;
          const accent =
            toast.tone === "success"
              ? "border-emerald-500/40 text-emerald-400"
              : toast.tone === "error"
                ? "border-rose-500/40 text-rose-400"
                : "border-cyan-500/40 text-cyan-400";
          return (
            <motion.div
              key={toast.id}
              initial={{ opacity: 0, y: 16, scale: 0.96 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: 10, scale: 0.96 }}
              className={`glass-card pointer-events-auto rounded-xl px-4 py-3 flex items-center gap-2.5 border ${accent}`}
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span className="text-xs font-medium text-[var(--text-primary)]">{toast.message}</span>
            </motion.div>
          );
        })}
      </AnimatePresence>
    </div>
  );
}
