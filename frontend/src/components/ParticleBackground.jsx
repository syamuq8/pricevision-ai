import React, { useEffect, useRef, useContext } from 'react';
import { ThemeContext } from '../context/ThemeContext';

/**
 * Interactive full-viewport animated particle constellation canvas.
 * Adapts particle palette, glow alpha, and connection opacity to light/dark theme.
 */
export default function ParticleBackground() {
  const canvasRef = useRef(null);
  const { theme } = useContext(ThemeContext);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const prefersReducedMotion =
      typeof window !== 'undefined' &&
      window.matchMedia &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    let animFrameId = 0;
    let width = window.innerWidth;
    let height = window.innerHeight;
    const pointer = { x: -9999, y: -9999, active: false };

    const isDark = theme === 'dark';
    const palette = isDark
      ? ['16, 185, 129', '34, 211, 238', '20, 184, 166', '245, 158, 11']
      : ['5, 150, 105', '2, 132, 199', '13, 148, 136', '14, 165, 233'];

    const particleCount = Math.min(85, Math.max(36, Math.floor((width * height) / 19000)));
    const linkDistance = 140;
    const mouseRadius = 170;

    const particles = Array.from({ length: particleCount }, () => {
      const layer = Math.random();
      const speedScale = 0.28 + layer * 0.55;
      const angle = Math.random() * Math.PI * 2;
      return {
        x: Math.random() * width,
        y: Math.random() * height,
        vx: Math.cos(angle) * speedScale,
        vy: Math.sin(angle) * speedScale,
        radius: 1.4 + layer * 2.2,
        color: palette[Math.floor(Math.random() * palette.length)],
        alpha: isDark ? 0.35 + layer * 0.5 : 0.25 + layer * 0.38,
        pulsePhase: Math.random() * Math.PI * 2,
      };
    });

    const resizeCanvas = () => {
      width = window.innerWidth;
      height = window.innerHeight;
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = width * dpr;
      canvas.height = height * dpr;
      canvas.style.width = `${width}px`;
      canvas.style.height = `${height}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };

    const handleMouseMove = (e) => {
      pointer.x = e.clientX;
      pointer.y = e.clientY;
      pointer.active = true;
    };

    const handleMouseLeave = () => {
      pointer.active = false;
    };

    resizeCanvas();
    window.addEventListener('resize', resizeCanvas);
    window.addEventListener('mousemove', handleMouseMove, { passive: true });
    window.addEventListener('mouseleave', handleMouseLeave);

    const drawFrame = () => {
      ctx.clearRect(0, 0, width, height);

      for (let i = 0; i < particles.length; i++) {
        const p = particles[i];

        if (!prefersReducedMotion) {
          p.x += p.vx;
          p.y += p.vy;
          p.pulsePhase += 0.02;

          if (pointer.active) {
            const dx = pointer.x - p.x;
            const dy = pointer.y - p.y;
            const distSq = dx * dx + dy * dy;
            if (distSq > 1 && distSq < mouseRadius * mouseRadius) {
              const dist = Math.sqrt(distSq);
              const pull = (1 - dist / mouseRadius) * 0.018;
              p.vx += (dx / dist) * pull;
              p.vy += (dy / dist) * pull;
            }
          }

          // Clamp velocity so motion stays calm and organic
          const speed = Math.hypot(p.vx, p.vy);
          if (speed > 1.25) {
            p.vx = (p.vx / speed) * 1.25;
            p.vy = (p.vy / speed) * 1.25;
          }

          if (p.x < -20) p.x = width + 20;
          else if (p.x > width + 20) p.x = -20;
          if (p.y < -20) p.y = height + 20;
          else if (p.y > height + 20) p.y = -20;
        }

        const pulseAlpha = Math.min(0.95, p.alpha + Math.sin(p.pulsePhase) * 0.14);

        // Connect neighboring particles with subtle constellation filaments
        for (let j = i + 1; j < particles.length; j++) {
          const q = particles[j];
          const dx = p.x - q.x;
          const dy = p.y - q.y;
          const dist = Math.hypot(dx, dy);
          if (dist < linkDistance) {
            const lineAlpha = (1 - dist / linkDistance) * (isDark ? 0.24 : 0.16);
            ctx.beginPath();
            ctx.moveTo(p.x, p.y);
            ctx.lineTo(q.x, q.y);
            ctx.strokeStyle = `rgba(${p.color}, ${lineAlpha.toFixed(3)})`;
            ctx.lineWidth = 0.85;
            ctx.stroke();
          }
        }

        // Interactive cursor tether lines
        if (pointer.active) {
          const mdx = pointer.x - p.x;
          const mdy = pointer.y - p.y;
          const mDist = Math.hypot(mdx, mdy);
          if (mDist < mouseRadius) {
            const mAlpha = (1 - mDist / mouseRadius) * (isDark ? 0.36 : 0.24);
            ctx.beginPath();
            ctx.moveTo(p.x, p.y);
            ctx.lineTo(pointer.x, pointer.y);
            ctx.strokeStyle = isDark
              ? `rgba(34, 211, 238, ${mAlpha.toFixed(3)})`
              : `rgba(13, 148, 136, ${mAlpha.toFixed(3)})`;
            ctx.lineWidth = 1.05;
            ctx.stroke();
          }
        }

        // Outer soft halo
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.radius * 2.4, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(${p.color}, ${(pulseAlpha * 0.2).toFixed(3)})`;
        ctx.fill();

        // Crisp glowing core
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.radius, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(${p.color}, ${pulseAlpha.toFixed(3)})`;
        ctx.fill();
      }

      if (!prefersReducedMotion) {
        animFrameId = window.requestAnimationFrame(drawFrame);
      }
    };

    drawFrame();

    return () => {
      window.cancelAnimationFrame(animFrameId);
      window.removeEventListener('resize', resizeCanvas);
      window.removeEventListener('mousemove', handleMouseMove);
      window.removeEventListener('mouseleave', handleMouseLeave);
    };
  }, [theme]);

  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      className="fixed inset-0 z-0 pointer-events-none"
    />
  );
}
