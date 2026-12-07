import React from "react";
import { createRoot } from "react-dom/client";
import App from "./App.jsx";
// 글꼴은 외부 CDN 대신 패키지에서 불러와 서버 안에서 내려준다
import "pretendard/dist/web/variable/pretendardvariable-dynamic-subset.css";
import "@fontsource/ibm-plex-mono/500.css";
import "./styles.css";

document.documentElement.setAttribute("data-theme", "light");
createRoot(document.getElementById("root")).render(<App />);
