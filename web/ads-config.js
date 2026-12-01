// Google AdSense configuration for ReverseEngineerMusic.
// HOW TO ACTIVATE (2 minutes, once you have an AdSense account):
//  1. In AdSense, add site ReverseEngineerMusic.nemonit.com and get approved.
//  2. Copy your publisher ID (looks like ca-pub-1234567890123456) below.
//  3. In AdSense > Ads > By ad unit, create 3 display units and paste
//     each numeric slot ID below (top / results / bottom).
//  4. Replace pub-XXXXXXXXXXXXXXXX in ads.txt with your real ID.
//  5. Redeploy: python3 deploy_pages.py (see README).
// Until CLIENT_ID is a real ca-pub- ID, ads stay OFF and the page shows
// quiet "Advertisement" placeholders instead, so the site never breaks
// and never shows a blank / error ad.
window.REM_ADS = {
  CLIENT_ID: "ca-pub-XXXXXXXXXXXXXXXX", // <-- replace with your AdSense publisher ID
  SLOTS: {
    top_leaderboard: "0000000000", // 728x90 / responsive, under header
    in_results: "0000000000",      // responsive, after analysis results
    bottom_rectangle: "0000000000" // 300x250 / responsive, before footer
  },
  ENABLED: false // set to true only after CLIENT_ID + SLOTS are real
};
