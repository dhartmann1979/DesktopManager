// Zeichnet das Hintergrundbild des Windows-Designs. Aufruf im Projektordner: node tools/windows/hintergrund.js
const { chromium } = require('playwright');

const PAGE = `<body style="margin:0;background:#04051A"><svg width="3840" height="2160" viewBox="0 0 3840 2160" xmlns="http://www.w3.org/2000/svg">
<defs><linearGradient id="n" gradientUnits="userSpaceOnUse" x1="0" y1="2160" x2="3840" y2="0"><stop offset="0" stop-color="#38C6FF"/><stop offset=".5" stop-color="#1E6BFF"/>
<stop offset="1" stop-color="#C74BFF"/></linearGradient>
<radialGradient id="a"><stop offset="0" stop-color="#1E6BFF" stop-opacity=".42"/><stop offset="1" stop-color="#1E6BFF" stop-opacity="0"/></radialGradient>
<radialGradient id="b"><stop offset="0" stop-color="#B02BFF" stop-opacity=".34"/><stop offset="1" stop-color="#B02BFF" stop-opacity="0"/></radialGradient>
<filter id="g" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="26"/></filter></defs>
<ellipse cx="700" cy="1700" rx="1900" ry="1200" fill="url(#a)"/><ellipse cx="3200" cy="420" rx="1800" ry="1200" fill="url(#b)"/>
<g filter="url(#g)" opacity=".75" stroke-linejoin="round"><path d="M-900 2300L-280 1180H600L1400 -150" fill="none" stroke="url(#n)" stroke-width="3" stroke-opacity="0.35"/><path d="M-640 2300L-20 1180H860L1660 -150" fill="none" stroke="url(#n)" stroke-width="7" stroke-opacity="0.9"/><path d="M-560 2300L60 1180H940L1740 -150" fill="none" stroke="url(#n)" stroke-width="2" stroke-opacity="0.5"/><path d="M1150 2300L1770 1180H2650L3450 -150" fill="none" stroke="url(#n)" stroke-width="3" stroke-opacity="0.45"/><path d="M1420 2300L2040 1180H2920L3720 -150" fill="none" stroke="url(#n)" stroke-width="8" stroke-opacity="0.95"/><path d="M1510 2300L2130 1180H3010L3810 -150" fill="none" stroke="url(#n)" stroke-width="2" stroke-opacity="0.4"/><path d="M2500 2300L3120 1180H4000L4800 -150" fill="none" stroke="url(#n)" stroke-width="3" stroke-opacity="0.3"/></g><g><path d="M-900 2300L-280 1180H600L1400 -150" fill="none" stroke="url(#n)" stroke-width="3" stroke-opacity="0.35"/><path d="M-640 2300L-20 1180H860L1660 -150" fill="none" stroke="url(#n)" stroke-width="7" stroke-opacity="0.9"/><path d="M-560 2300L60 1180H940L1740 -150" fill="none" stroke="url(#n)" stroke-width="2" stroke-opacity="0.5"/><path d="M1150 2300L1770 1180H2650L3450 -150" fill="none" stroke="url(#n)" stroke-width="3" stroke-opacity="0.45"/><path d="M1420 2300L2040 1180H2920L3720 -150" fill="none" stroke="url(#n)" stroke-width="8" stroke-opacity="0.95"/><path d="M1510 2300L2130 1180H3010L3810 -150" fill="none" stroke="url(#n)" stroke-width="2" stroke-opacity="0.4"/><path d="M2500 2300L3120 1180H4000L4800 -150" fill="none" stroke="url(#n)" stroke-width="3" stroke-opacity="0.3"/></g></svg></body>`;

(async () => {
    const browser = await chromium.launch();
    const page = await browser.newPage({ viewport: { width: 3840, height: 2160 } });
    await page.setContent(PAGE);
    await page.screenshot({ path: 'desktopmanager/assets/hintergrund.jpg', type: 'jpeg', quality: 88 });
    await browser.close();
})();
