// ReverseEngineerMusic — Google AdSense loader.
// Only loads Google's script when ads are configured (see ads-config.js).
// Otherwise each .ad-slot keeps its placeholder text and the layout stays intact.
(function () {
  var cfg = window.REM_ADS || {};
  var on = cfg.ENABLED && cfg.CLIENT_ID && cfg.CLIENT_ID.indexOf('XXXXXXXXXXXXXXXX') === -1;
  document.querySelectorAll('.ad-slot').forEach(function (el) {
    if (!on) {
      el.classList.add('ad-placeholder');
      el.innerHTML = '<span>Advertisement</span>';
      return;
    }
    var ins = document.createElement('ins');
    ins.className = 'adsbygoogle';
    ins.style.display = 'block';
    ins.setAttribute('data-ad-client', cfg.CLIENT_ID);
    ins.setAttribute('data-ad-slot', el.getAttribute('data-slot') || '');
    ins.setAttribute('data-ad-format', 'auto');
    ins.setAttribute('data-full-width-responsive', 'true');
    el.appendChild(ins);
  });
  if (!on) return;
  var s = document.createElement('script');
  s.async = true;
  s.src = 'https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=' + encodeURIComponent(cfg.CLIENT_ID);
  s.crossOrigin = 'anonymous';
  s.onload = function () {
    document.querySelectorAll('.adsbygoogle').forEach(function () {
      try { (window.adsbygoogle = window.adsbygoogle || []).push({}); } catch (e) {}
    });
  };
  document.head.appendChild(s);
})();
