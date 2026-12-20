// Jarvis (fork) — visual Neon.
// Autor: Ápio Carniello e Silva
// Empresa: Marion
// Projeto original: Jarvis, de Mateus Miranda (mateusmirandaia/jarvis) — licença MIT.
// Visual "Neon": cidade cyberpunk com luzes neon que pulsam ao ritmo da voz.
const canvas = document.getElementById('orb');
const ctx = canvas.getContext('2d');
let w, h, cx, cy;
let tempo = 0;
let volume = 0;
let estado = 'listening'; // listening, thinking, speaking

const edificios = [];
const NUM_EDIFICIOS = 14;
for (let i = 0; i < NUM_EDIFICIOS; i++) {
  edificios.push({
    x: (i / NUM_EDIFICIOS) * 100,
    largura: 4 + Math.random() * 6,
    altura: 30 + Math.random() * 50,
    cor: `hsl(${180 + Math.random() * 60}, 80%, 60%)`,
    luzes: [],
  });
  for (let j = 0; j < 6; j++) {
    edificios[i].luzes.push({
      y: 10 + j * 8,
      ativa: Math.random() > 0.7,
      brilho: 0,
    });
  }
}

function resize() {
  w = canvas.width = canvas.parentElement.clientWidth;
  h = canvas.height = canvas.parentElement.clientHeight;
  cx = w / 2;
  cy = h / 2;
}
resize();
window.addEventListener('resize', resize);

function desenhar() {
  ctx.clearRect(0, 0, w, h);
  tempo += 0.02;

  const pulso = 1 + Math.sin(tempo * 2) * 0.15 * (1 + volume);

  // Ceu noturno gradiente
  const grad = ctx.createLinearGradient(0, 0, 0, h);
  grad.addColorStop(0, '#0a0a1a');
  grad.addColorStop(1, '#1a1a2e');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, w, h);

  // Estrelas
  ctx.fillStyle = '#ffffff';
  for (let i = 0; i < 40; i++) {
    const x = (i * 73) % w;
    const y = (i * 173) % h;
    const brilho = 0.3 + 0.7 * Math.sin(tempo + i);
    ctx.globalAlpha = brilho;
    ctx.fillRect(x, y, 1.5, 1.5);
  }
  ctx.globalAlpha = 1;

  // Edificios
  const baseY = h * 0.75;
  for (const predio of edificios) {
    const x = (predio.x / 100) * w;
    const larg = predio.largura / 100 * w;
    const alt = predio.altura * pulso * (1 + volume * 0.5);
    ctx.fillStyle = predio.cor;
    ctx.fillRect(x, baseY - alt, larg, alt);

    // Luzes neon
    for (const luz of predio.luzes) {
      const ativa = luz.ativa || (Math.sin(tempo * 3 + luz.y) > 0.5);
      if (ativa) {
        ctx.fillStyle = predio.cor;
        ctx.globalAlpha = 0.4 + 0.6 * Math.abs(Math.sin(tempo * 4 + luz.y));
        ctx.fillRect(x + 2, baseY - alt + luz.y, larg - 4, 4);
        ctx.globalAlpha = 1;
      }
    }
  }

  // Orb central neon
  const orbRaio = 40 + volume * 30 + Math.sin(tempo) * 5;
  const gradOrb = ctx.createRadialGradient(cx, cy, 0, cx, cy, orbRaio);
  if (estado === 'speaking') {
    gradOrb.addColorStop(0, '#00ffff');
    gradOrb.addColorStop(0.4, '#0088ff');
    gradOrb.addColorStop(1, 'transparent');
  } else if (estado === 'thinking') {
    gradOrb.addColorStop(0, '#ff00ff');
    gradOrb.addColorStop(0.4, '#8800ff');
    gradOrb.addColorStop(1, 'transparent');
  } else {
    gradOrb.addColorStop(0, '#00ff88');
    gradOrb.addColorStop(0.4, '#0088ff');
    gradOrb.addColorStop(1, 'transparent');
  }
  ctx.fillStyle = gradOrb;
  ctx.beginPath();
  ctx.arc(cx, cy, orbRaio, 0, Math.PI * 2);
  ctx.fill();

  // Anel pulso
  const anelRaio = orbRaio + 10 + Math.sin(tempo * 3) * 10;
  ctx.strokeStyle = estado === 'speaking' ? '#00ffff' : estado === 'thinking' ? '#ff00ff' : '#00ff88';
  ctx.lineWidth = 2;
  ctx.globalAlpha = 0.6 + 0.4 * Math.sin(tempo * 2);
  ctx.beginPath();
  ctx.arc(cx, cy, anelRaio, 0, Math.PI * 2);
  ctx.stroke();
  ctx.globalAlpha = 1;

  requestAnimationFrame(desenhar);
}

// API chamada pela janela do Jarvis
window.jarvisVisual = {
  setVolume: (v) => { volume = v; },
  setEstado: (e) => { estado = e; },
  start: desenhar,
};

desenhar();
