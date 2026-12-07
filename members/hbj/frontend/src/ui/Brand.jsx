/* TradePilot 로고(종이비행기) + 이름. 누르면 홈으로. 상단 막대와 홈 화면 왼쪽 위에서 같이 쓴다 (hbj 12.07) */
export default function Brand({ onClick }) {
  return (
    <button className="brand" onClick={onClick} title="처음 화면으로" aria-label="TradePilot 처음 화면으로">
      <span className="brand-mark"><svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M2.8 10.6 20.6 3.2c.5-.2 1 .3.8.8L14 21.6c-.2.5-.9.5-1.1 0l-2.6-6.8-6.9-2.7c-.5-.2-.5-1 0-1.2Z" fill="currentColor" />
        <path d="m10.3 14.8 10.6-11.2" stroke="#fff" strokeWidth="1.6" strokeLinecap="round" fill="none" /></svg></span>TradePilot
    </button>
  );
}
