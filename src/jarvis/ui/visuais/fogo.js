// Jarvis (fork) — visual Fogo.
// Autor: Ápio Carniello e Silva
// Empresa: Marion
// Projeto original: Jarvis, de Mateus Miranda (mateusmirandaia/jarvis) — licença MIT.
// Visual "Fogo": chamas que dançam no centro, com faíscas que sobem.
const canvas = document.getElementById('orb');
const ctx = canvas.getContext('2d');
let w, h, cx, cy;
let tempo = 0;
let volume = 0;
let estado = 'listening';

const faíscas = [];
for (let i = 0; i < 30; i++) {
  faíscas.push({
    x: 0, y: 0, vy: 0, vida: 0, vidaMax: 0, tamanho: 0,
  });
}

function resetFaisca(s) {
  s.x = cx + (Math.random() - 0.5) * 20;
  s.y = h * 0.85;
  s.vy = -(2 + Math.random() * 3);
  s.vida = 0;
  s.vidaMax = 20 + Math.random() * 30;
  s.tamanho = 2 + Math.random() * 3;
}

faíscas.forEach(resetFaisca);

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

  // Fundo escuro
  ctx.fillStyle = '#0a0a00';
  ctx.fillRect(0, 0, w, h);

  // Fumaça
  ctx.fillStyle = 'rgba(40, 30, 20, 0.3)';
  for (let i = 0; i < 10; i++) {
    const fx = cx + Math.sin(tempo + i) * 30;
    const fy = h * 0.8 - i * 15;
    ctx.beginPath();
    ctx.arc(fx, fy, 20 + i * 5, 0, Math.PI * 2);
    ctx.fill();
  }

  // Chamas centrais
  const intensidade = 1 + volume;
  const numCamadas = 6;
  for (let c = 0; c < numCamadas; c++) {
    const progresso = c / numCamadas;
    const raio = 20 + intensidade * 30 * (1 - progresso) + Math.sin(tempo * 3 + c) * 5;
    const altura = 40 + intensidade * 60 * (1 - progresso);
    const grad = ctx.createRadialGradient(cx, cy * 0.85, 0, cx, cy * 0.85, raio);
    if (estado === 'speaking') {
      grad.addColorStop(0, '#ffff00');
      grad.addColorStop(0.3, '#ffaa00');
      grad.addColorStop(0.7, '#ff4400');
      grad.addColorStop(1, 'transparent');
    } else if (estado === 'thinking') {
      grad.addColorStop(0, '#ffaa00');
      grad.addColorStop(0.3, '#ff4400');
      grad.addColorStop(0.7, '#880000');
      grad.addColorStop(1, 'transparent');
    } else {
      grad.addColorStop(0, '#ff4400');
      grad.addColorStop(0.3, '#880000');
      grad.addColorStop(0.7, '#440000');
      grad.addColorStop(1, 'transparent');
    }
    ctx.fillStyle = grad;
    ctx.beginPath();
    ctx.ellipse(cx, cy * 0.85 - altura * (1 - progresso), raio * 0.7, altura * (1 - progresso), 0, 0, Math.PI * 2);
    ctx.fill();
  }

  // Faíscas
  for (const s of faíscas) {
    s.y += s.vy;
    s.x += Math.sin(tempo + s.vida) * 0.5;
    s.vida++;
    if (s.vida > s.vidaMax || s.y < h * 0.4) {
      resetFaisca(s);
    }
    const vidaPct = 1 - s.vida / s.vidaMax;
    ctx.fillStyle = `rgba(255, ${Math.floor(150 + vidaPct * 100)}, 0, ${vidaPct * 0.8})`;
    ctx.beginPath();
    ctx.arc(s.x, s.y, s.tamanho * vidaPct, 0, Math.PI * 2);
    ctx.fill();
  }

  // Brilho central
  const brilhoRaio = 15 + intensidade * 10 + Math.sin(tempo * 4) * 3;
  const brilhoGrad = ctx.createRadialGradient(cx, cy * 0.85, 0, cx, cy * 0.85, brilhoRaio);
  brilhoGrad.addColorStop(0, '#ffffff');
  brilhoGrad.addColorStop(0.5, '#ffff00');
  brilhoGrad.addColorStop(1, 'transparent');
  ctx.fillStyle = brilhoGrad;
  ctx.beginPath();
  ctx.arc(cx, cy * 0.85, brilhoRaio, 0, Math.PI * 2);
  ctx.fill();

  requestAnimationFrame(desenhar);
}

window.jarvisVisual = {
  setVolume: (v) => { volume = v; },
  setEstado: (e) => { estado = e; },
  start: desenhar,
};

desenhar();
