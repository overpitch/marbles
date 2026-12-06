declare global {
  namespace App {}

  interface ImportMetaEnv {
    /** Data build served under /data/<build>/ (default: the committed fixture). */
    readonly VITE_DATA_BUILD?: string;
  }
}

export {};
