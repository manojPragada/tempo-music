import { create } from "zustand";

export interface Toast {
  id: number;
  message: string;
  undo?: () => void;
}

interface ToastState {
  toasts: Toast[];
  show: (message: string, undo?: () => void) => void;
  dismiss: (id: number) => void;
}

let seq = 0;

export const useToast = create<ToastState>((set) => ({
  toasts: [],
  show: (message, undo) => {
    const id = ++seq;
    set((s) => ({ toasts: [...s.toasts, { id, message, undo }] }));
    setTimeout(() => set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) })), 5000);
  },
  dismiss: (id) => set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) })),
}));
