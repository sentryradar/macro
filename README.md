# macro

**SentryRadar 거시경제 아카이브**(`https://sentryradar.github.io/macro/`) 저장소입니다. 미국(`US`), 한국(`KR`), 일본(`JP`), 중국(`CN`) 주요 거시경제 지표를 다룹니다.

## 배포 방법 (GitHub 웹 UI)

1. `sentryradar` 조직에 공개 저장소 `macro`를 생성합니다.
2. 이 폴더 안의 모든 파일과 폴더(`index.html`, `posts/`, `assets/`)를 `main` 브랜치에 업로드합니다.
3. **Settings → Pages → Deploy from a branch** → `main` / `/ (root)`로 설정합니다.

## 새 지표 브리핑 추가 방법

1. `posts/sample-indicator.html`을 복사해 `posts/YYYYMMDD-국가코드-지표명.html`로 저장합니다.
2. 실제치·예상치·이전치 카드, 핵심 해석, 환율/금리/증시 영향, 공식 출처 링크를 채우고 하단 투자 면책 고지 문구를 유지합니다.
3. `index.html`의 `INDICATORS` 배열 맨 위에 아래 형식으로 항목을 추가합니다:

```js
{
  title: "중국 CPI · PPI — 2026년 12월",
  url: "posts/20261210-cn-cpi.html",
  date: "2026-12-10",
  country: "CN", // US, KR, JP, CN 중 하나
  indicator: "CPI · 물가",
  excerpt: "목록 카드에 표시할 1~2문장 요약"
}
```

## Google AdSense 설정

- 광고 슬롯은 글 최하단과 목록 최하단에만 조용히 배치되어 있으며, 승인 전까지는 `.ad-slot`에 의해 숨겨져 있습니다.
- 승인 후 `.ad-slot`에 `is-active` 클래스를 추가하고 주석 안의 `<ins class="adsbygoogle">` 코드를 활성화하세요.
