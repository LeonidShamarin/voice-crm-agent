// Copyright (c) 2026 Leonid Shamarin. All rights reserved. Use needs permission, see LICENSE.
// The face of the agent: an original drawing, animated by the sound of the voice.
const SVG = `
<svg viewBox="0 0 360 220" preserveAspectRatio="xMidYMin slice" aria-hidden="true">
  <defs>
    <linearGradient id="aWall" x1="0" x2="1" y2="1"><stop stop-color="#d9d6e6"/><stop offset="1" stop-color="#9d92bd"/></linearGradient>
    <linearGradient id="aGlow" x2="0" y2="1"><stop stop-color="#d9a8ff"/><stop offset="1" stop-color="#d9a8ff" stop-opacity="0"/></linearGradient>
    <linearGradient id="aArt" x2="1" y2="1"><stop stop-color="#6f5aa8"/><stop offset="1" stop-color="#d7c4f2"/></linearGradient>
    <radialGradient id="aSkin" cx=".42" cy=".38" r=".75"><stop stop-color="#fff"/><stop offset=".6" stop-color="#f0edf4"/><stop offset="1" stop-color="#b9b1c9"/></radialGradient>
    <linearGradient id="aBody" x2="0" y2="1"><stop stop-color="#fbfafd"/><stop offset="1" stop-color="#bdb5cc"/></linearGradient>
    <linearGradient id="aDark" x2="1"><stop stop-color="#15131c"/><stop offset=".5" stop-color="#4a4459"/><stop offset="1" stop-color="#15131c"/></linearGradient>
    <radialGradient id="aIris"><stop offset=".3" stop-color="#241b3a"/><stop offset=".45" stop-color="#7c5cc4"/><stop offset="1" stop-color="#3f2d73"/></radialGradient>
    <linearGradient id="aLip" x2="0" y2="1"><stop stop-color="#b8687f"/><stop offset="1" stop-color="#d58a9d"/></linearGradient>
    <filter id="aBlur"><feGaussianBlur stdDeviation="2.2"/></filter>
    <filter id="aSoft"><feGaussianBlur stdDeviation="3.5"/></filter>
    <clipPath id="aEyeL"><path d="M143 91 Q153 81 167 92 Q155 99 143 91Z"/></clipPath>
    <clipPath id="aEyeR"><path d="M217 91 Q207 81 193 92 Q205 99 217 91Z"/></clipPath>
    <clipPath id="aMouth"><path class="hole"/></clipPath>
  </defs>
  <g filter="url(#aBlur)">
    <rect x="-10" y="-10" width="380" height="240" fill="url(#aWall)"/>
    <rect x="42" y="24" width="58" height="78" fill="#f4f2f8"/><rect x="48" y="30" width="46" height="66" fill="url(#aArt)"/>
    <rect x="258" y="52" width="110" height="5" fill="#f7f3fb"/><rect x="258" y="57" width="110" height="34" fill="url(#aGlow)"/>
    <rect x="258" y="122" width="110" height="5" fill="#f7f3fb"/><rect x="258" y="127" width="110" height="34" fill="url(#aGlow)"/>
    <path d="M282 52v-14q6-6 12 0v14zM316 122v-20h16v20zM290 122v-12h12v12z" fill="#6d6289"/>
    <path d="M326 52q-14-20-6-34q10 12 8 34q4-24 18-28q0 18-16 28z" fill="#5d8a72"/>
    <path d="M-4 220q-4-60 22-92q4 34-6 60q14-34 30-38q-2 36-24 70z" fill="#5d8a72"/>
  </g>
  <g class="body">
    <path d="M84 226 Q88 184 128 174 L160 164 H200 L232 174 Q272 184 276 226Z" fill="url(#aBody)"/>
    <path d="M152 168 Q180 206 208 168 L202 158 H158Z" fill="url(#aDark)"/>
    <path d="M118 226 Q120 200 112 182M242 226 Q240 200 248 182M180 194V226" stroke="#8f86a3" fill="none"/>
    <path d="M96 196 q12-12 18 2 q0 16-10 28 h-18z M264 196 q-12-12-18 2 q0 16 10 28 h18z" fill="url(#aDark)"/>
    <circle class="light" cx="180" cy="207" r="4.5"/>
  </g>
  <path d="M160 130 L157 174 Q180 190 203 174 L200 130Z" fill="url(#aDark)"/>
  <path d="M159 152 Q180 163 201 152M158 162 Q180 174 202 162" stroke="#8a6fc9" stroke-width="1.4" fill="none" opacity=".8"/>
  <g class="head">
    <path d="M128 74 Q128 18 180 18 Q232 18 232 74 L228 104 H132Z" fill="url(#aBody)"/>
    <path d="M134 72 Q134 32 180 32 Q226 32 226 72 Q228 108 210 130 Q194 149 180 149 Q166 149 150 130 Q132 108 134 72Z" fill="url(#aSkin)"/>
    <path d="M136 64 Q140 36 180 36 Q220 36 224 64" stroke="#a79fb8" stroke-width="1.2" fill="none"/>
    <path d="M180 18V36M150 28l7 13M210 28l-7 13" stroke="#b5adc5" fill="none"/>
    <path d="M168 50h24l-4 6h-16z" fill="#8a6fc9" opacity=".55"/>
    <g filter="url(#aSoft)"><ellipse cx="150" cy="113" rx="9" ry="6" fill="#e9b9c6" opacity=".6"/><ellipse cx="210" cy="113" rx="9" ry="6" fill="#e9b9c6" opacity=".6"/></g>
    <path d="M139 100 Q146 126 164 140M221 100 Q214 126 196 140" stroke="#c4bcd2" fill="none"/>
    <g fill="url(#aDark)"><rect x="121" y="66" width="13" height="40" rx="6.5"/><rect x="226" y="66" width="13" height="40" rx="6.5"/><path d="M127 68 Q124 10 180 10 Q236 10 233 68 L229 68 Q230 15 180 15 Q130 15 131 68Z"/></g>
    <rect class="light" x="119" y="76" width="3.4" height="20" rx="1.7"/><rect class="light" x="237.600" y="76" width="3.4" height="20" rx="1.7"/>
    <g class="brows" stroke="#5b4e6b" stroke-width="2.6" stroke-linecap="round" fill="none"><path d="M138 75 Q150 66 167 73"/><path d="M222 75 Q210 66 193 73"/></g>
    <g transform="translate(154 91) scale(1.22 1.3) translate(-154 -91)"><g clip-path="url(#aEyeL)"><rect x="140" y="78" width="30" height="24" fill="#fbf9ff"/><g class="gaze"><circle cx="155.500" cy="90" r="6.800" fill="url(#aIris)"/><circle cx="157.600" cy="87.500" r="1.800" fill="#fff"/></g><rect class="lid" x="140" y="78" width="30" height="24" fill="#d9d2e3"/></g>
    <path d="M141 92 Q153 80 167 92M141 92l-4-3" stroke="#2c2438" stroke-width="2" stroke-linecap="round" fill="none"/></g>
    <g transform="translate(206 91) scale(1.22 1.3) translate(-206 -91)"><g clip-path="url(#aEyeR)"><rect x="190" y="78" width="30" height="24" fill="#fbf9ff"/><g class="gaze"><circle cx="204.500" cy="90" r="6.800" fill="url(#aIris)"/><circle cx="206.600" cy="87.500" r="1.800" fill="#fff"/></g><rect class="lid" x="190" y="78" width="30" height="24" fill="#d9d2e3"/></g>
    <path d="M219 92 Q207 80 193 92M219 92l4-3" stroke="#2c2438" stroke-width="2" stroke-linecap="round" fill="none"/></g>
    <path d="M177 88 Q176 103 173 109 Q180 114 187 109" stroke="#b3a8c2" stroke-width="1.500" stroke-linecap="round" fill="none"/>
    <path class="hole" fill="#3a1624"/>
    <g clip-path="url(#aMouth)"><rect class="teeth" x="164" y="0" width="32" height="5" rx="2" fill="#fdfbff"/><ellipse class="tongue" cx="180" rx="9" ry="4" fill="#c4596f"/></g>
    <path class="upper" fill="url(#aLip)"/><path class="lower" fill="url(#aLip)"/>
  </g>
</svg>`;

export function createAvatar(box) {
  box.innerHTML = SVG; // a constant of this file, no outside data
  const all = (name) => box.querySelectorAll(`.${name}`), one = (name) => box.querySelector(`.${name}`);
  const still = matchMedia("(prefers-reduced-motion: reduce)");
  let open = 0, wide = 0.5, gazeX = 0, gazeY = 0, tilt = 0, blinkAt = 2000, last = 0;

  function mouth() {
    const y = 126, w = 13.5 + wide * 4 - open * 3, gap = open * 11, l = 180 - w, r = 180 + w;
    const top = y - gap * 0.3, low = y + gap * 0.7, smile = 3.2 - 1.4 * open;
    const hole = `M${l} ${y - smile} Q180 ${top - gap * 0.3 + 1} ${r} ${y - smile} Q180 ${low + gap * 0.6 + 1} ${l} ${y - smile}Z`;
    for (const x of all("hole")) x.setAttribute("d", hole);
    one("upper").setAttribute("d", `M${l - 1.5} ${y - smile} Q${180 - w * 0.5} ${top - 4} 177 ${top - 4.2} Q180 ${top - 2.8} 183 ${top - 4.2} Q${180 + w * 0.5} ${top - 4} ${r + 1.5} ${y - smile} Q180 ${top - gap * 0.3 + 1.4} ${l - 1.5} ${y - smile}Z`);
    one("lower").setAttribute("d", `M${l - 1} ${y - smile} Q180 ${low + gap * 0.6 + 0.8} ${r + 1} ${y - smile} Q${180 + w * 0.5} ${low + 6.5} 180 ${low + 7} Q${180 - w * 0.5} ${low + 6.5} ${l - 1} ${y - smile}Z`);
    one("teeth").setAttribute("y", top - gap * 0.15 - 2.2 + open * 1.2);
    one("tongue").setAttribute("cy", low + gap * 0.3 + 1);
  }

  // `sound` is { open, wide } from 0 to 1, taken from the voice that is playing now.
  return function draw(now, mode, sound) {
    const k = Math.min(1, (now - last) / 1000 * 22); last = now;
    open += (sound.open - open) * k; wide += (sound.wide - wide) * k * 0.6;
    if (open < 0.01) open = 0;
    mouth();
    const calm = still.matches, slow = k * 0.18, think = mode === "thinking";
    gazeX += ((think ? 3.2 : calm ? 0 : Math.sin(now / 2900) * 0.7) - gazeX) * slow;
    gazeY += ((think ? -2.6 : 0) - gazeY) * slow;
    tilt += ((mode === "hearing" ? 2.6 : think ? -2 : 0) - tilt) * slow;
    for (const x of all("gaze")) x.setAttribute("transform", `translate(${gazeX} ${gazeY})`);
    if (now > blinkAt + 170) blinkAt = now + 2200 + Math.random() * 3000;
    const shut = calm || now < blinkAt ? 0 : Math.sin(((now - blinkAt) / 170) * Math.PI);
    for (const x of all("lid")) x.setAttribute("transform", `translate(0 ${-24 + Math.max(0, shut) * 22})`);
    const sway = calm ? 0 : Math.sin(now / 1700) * 0.7 + open * Math.sin(now / 260) * 0.5;
    one("head").setAttribute("transform", `rotate(${tilt + sway} 180 150) translate(0 ${calm ? 0 : Math.sin(now / 2100) * 0.8})`);
    one("body").setAttribute("transform", `translate(0 ${calm ? 0 : Math.sin(now / 2100) * 0.6})`);
    one("brows").setAttribute("transform", `translate(0 ${mode === "hearing" ? -1.6 : -open * 1.2})`);
  };
}
