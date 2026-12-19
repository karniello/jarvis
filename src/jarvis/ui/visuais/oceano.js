// Jarvis (fork) — visual Oceano.
// Autor: Ápio Carniello e Silva
// Empresa: Marion
// Projeto original: Jarvis, de Mateus Miranda (mateusmirandaia/jarvis) — licença MIT.
// Visual "Oceano": ondas que sobem e descem, com refletor de luz na superficie.
const canvas = document.getElementById('orb');
const ctx = canvas.getContext('2d');
let w, h, cx, cy;
let tempo = 0;
let volume = 0;
let estado = 'listening';

const ondas = [];
const NUM_ONDAS = 5;
for (let i = 0; i < NUM_ONDAS; i++) {
  ondas.push({
    amplitude: 20 + i * 15,
    frequencia: 0.003 + i * 0.001,
    fase: Math.random() * Math.PI * 2,
    cor: `hsla(${180 + i * 20}, 70%, ${50 + i * 5}%, 0.6)`,
  });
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
  tempo += 0.015;

  // Ceu/agua profunda
  const grad = ctx.createLinearGradient(0, 0, 0, h);
  grad.addColorStop(0, '#001a33');
  grad.addColorStop(1, '#003366');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, w, h);

  // Linha do horizonte
  const horizonte = h * 0.55;
  ctx.strokeStyle = '#4a90e2';
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(0, horizonte);
  ctx.lineTo(w, horizonte);
  ctx.stroke();

  // Ondas
  for (const onda of ondas) {
    ctx.beginPath();
    ctx.moveTo(0, horizonte);
    for (let x = 0; x <= w; x += 10) {
      const y = horizonte + Math.sin(x * onda.frequencia + tempo * 2 + onda.fase) * onda.amplitude * (1 + volume);
      ctx.lineTo(x, y);
    }
    ctx.lineTo(w, horizonte);
    ctx.closePath();
    ctx.fillStyle = onda.cor;
    ctx.fill();
  }

  // Refletor de luz na agua
  const refletorX = cx + Math.sin(tempo) * 50;
  const refletorGrad = ctx.createRadialGradient(refletorX, h * 0.7, 0, refletorX, h * 0.7, 100 + volume * 50);
  refletorGrad.addColorStop(0, 'rgba(255, 255, 255, 0.4)');
  refletorGrad.addColorStop(1, 'rgba(255, 255, 255, 0)');
  ctx.fillStyle = refletorGrad;
  ctx.beginPath();
  ctx.arc(refletorX, h * 0.7, 100 + volume * 50, 0, Math.PI * 2);
  ctx.fill();

  // Orb central (bola de agua/cristal)
  const orbRaio = 35 + volume * 20 + Math.sin(tempo) * 3;
  const orbGrad = ctx.createRadialGradient(cx, cy, 0, cx, cy, orbRaio);
  if (estado === 'speaking') {
    orbGrad.addColorStop(0, '#ffffff');
    orbGrad.addColorStop(0.5, '#4a90e2');
    orbGrad.addColorStop(1, 'transparent');
  } else if (estado === 'thinking') {
    orbGrad.addColorStop(0, '#ffff00');
    orbGrad.addColorStop(0.5, '#4a90e2');
    orbGrad.addColorStop(1, 'transparent');
  } else {
    orbGrad.addColorStop(0, '#e3f2fd');
    orbGrad.addColorStop(0.5, '#4a90e2');
    orbGrad.addColorStop(1, 'transparent');
  }
  ctx.fillStyle = orbGrad;
  ctx.beginPath();
  ctx.arc(cx, cy * 0.9, orbRaio, 0, Math.PI * 2);
  ctx.fill();

  // Brilho do orb
  ctx.strokeStyle = estado === 'speaking' ? '#ffffff' : '#4a90e2';
  ctx.lineWidth = 2;
  ctx.globalAlpha = 0.7;
  ctx.beginPath();
  ctx.arc(cx, cy * 0.9, orbRaio + 5, 0, Math.PI * 2);
  ctx.stroke();
  ctx.globalAlpha = 1;

  requestAnimationFrame(desenhar);
}

window.jarvisVisual = {
  setVolume: (v) => { volume = v; },
  setEstado: (e) => { estado = e; },
  start: desenhar,
};

desenhar();
