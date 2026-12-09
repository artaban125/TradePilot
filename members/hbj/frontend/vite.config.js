import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

// 개발 중에는 /api 요청을 백엔드(FastAPI)로 넘긴다. 주소는 .env의 VITE_API_BASE_URL
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  return {
    plugins: [react()],
    server: {
      port: Number(env.VITE_PORT || 5173),
      proxy: {
        ...(env.VITE_API_BASE_URL ? { "/api": { target: env.VITE_API_BASE_URL, changeOrigin: true, rewrite: (p) => p.replace(/^\/api/, "") } } : {}),
        // 사진·스캔 원문 위치용 OCR 서버 (hbj 12-09 시험, members/hbj/ocr_test/ocr_server.py)
        ...(env.VITE_OCR_URL ? { "/ocr": { target: env.VITE_OCR_URL, changeOrigin: true } } : {})
      }
    }
  };
});
