import { create } from "zustand";

interface MediaUiShape {
  lightboxMediaId: string | null;
  openLightbox: (id: string) => void;
  closeLightbox: () => void;
}

export const useMediaUiStore = create<MediaUiShape>((set) => ({
  lightboxMediaId: null,
  openLightbox: (id) => set({ lightboxMediaId: id }),
  closeLightbox: () => set({ lightboxMediaId: null }),
}));
