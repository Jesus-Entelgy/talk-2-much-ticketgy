/* ---------- Fondo: carbono sobrio, estático ---------- */
(() => {
  const c = document.getElementById('beach');
  if (!c) return;
  const ctx = c.getContext('2d');

  // Tejido de carbono muy tenue (sarga 2x2)
  const s = 4, weave = document.createElement('canvas');
  weave.width = weave.height = s * 4;
  const g = weave.getContext('2d');
  for (let y = 0; y < 4; y++) for (let x = 0; x < 4; x++){
    g.fillStyle = ((x + y) % 4) < 2 ? 'rgba(255,255,255,.012)' : 'rgba(0,0,0,.08)';
    g.fillRect(x * s, y * s, s, s);
  }

  function draw(){
    const dpr = Math.min(devicePixelRatio || 1, 2), W = innerWidth, H = innerHeight;
    c.width = W * dpr; c.height = H * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.fillStyle = '#09090b'; ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = ctx.createPattern(weave, 'repeat'); ctx.fillRect(0, 0, W, H);
    // Luz cenital muy suave
    const r = ctx.createRadialGradient(W * .5, -H * .15, 0, W * .5, -H * .15, Math.max(W, H) * .9);
    r.addColorStop(0, 'rgba(190,200,215,.10)');
    r.addColorStop(.5, 'rgba(190,200,215,.025)');
    r.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = r; ctx.fillRect(0, 0, W, H);
  }

  draw();
  addEventListener('resize', draw);
})();
