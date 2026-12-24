/* ======================================================================
   ARTHURCORP — Site Behaviour
   ====================================================================== */

(function initCanvas() {
  const canvas = document.getElementById("bg-canvas");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  let width, height;
  let particles = [];

  function resize() {
    width = canvas.width = window.innerWidth;
    height = canvas.height = window.innerHeight;
  }
  window.addEventListener("resize", resize);
  resize();

  class Particle {
    constructor() {
      this.x = Math.random() * width;
      this.y = Math.random() * height;
      this.vx = (Math.random() - 0.5) * 0.6;
      this.vy = (Math.random() - 0.5) * 0.6;
      this.size = Math.random() * 2 + 1;
      this.alpha = Math.random() * 0.6 + 0.1;
      this.color = Math.random() > 0.5 ? "#22d3ee" : "#c084fc";
    }
    update() {
      this.x += this.vx;
      this.y += this.vy;
      if (this.x < 0 || this.x > width) this.vx *= -1;
      if (this.y < 0 || this.y > height) this.vy *= -1;
    }
    draw() {
      ctx.beginPath();
      ctx.arc(this.x, this.y, this.size, 0, Math.PI * 2);
      ctx.fillStyle = this.color;
      ctx.globalAlpha = this.alpha;
      ctx.fill();
    }
  }

  for (let i = 0; i < 50; i++) particles.push(new Particle());

  function animate() {
    ctx.clearRect(0, 0, width, height);
    particles.forEach((p, i) => {
      p.update();
      p.draw();
      for (let j = i + 1; j < particles.length; j++) {
        const p2 = particles[j];
        const dx = p.x - p2.x;
        const dy = p.y - p2.y;
        const dist = Math.sqrt(dx * dx + dy * dy);
        if (dist < 140) {
          ctx.beginPath();
          ctx.moveTo(p.x, p.y);
          ctx.lineTo(p2.x, p2.y);
          ctx.strokeStyle = "rgba(34, 211, 238, 0.08)";
          ctx.lineWidth = 0.6;
          ctx.stroke();
        }
      }
    });
    requestAnimationFrame(animate);
  }
  animate();
})();

(function initCursor() {
  const cursor = document.getElementById("cursor");
  const follower = document.getElementById("cursor-follower");
  if (!cursor || !follower) return;

  let mouseX = 0, mouseY = 0;
  let followerX = 0, followerY = 0;

  document.addEventListener("mousemove", (e) => {
    mouseX = e.clientX;
    mouseY = e.clientY;
    cursor.style.left = mouseX + "px";
    cursor.style.top = mouseY + "px";
  });

  document.addEventListener("mousedown", () => {
    cursor.style.width = "20px";
    cursor.style.height = "20px";
    cursor.style.transform = "translate(-50%, -50%) scale(0.8)";
  });
  document.addEventListener("mouseup", () => {
    cursor.style.width = "14px";
    cursor.style.height = "14px";
    cursor.style.transform = "translate(-50%, -50%) scale(1)";
  });

  const interactables = document.querySelectorAll("a, button, .btn, .tilt, input, textarea, select");
  interactables.forEach((el) => {
    el.addEventListener("mouseenter", () => {
      cursor.style.width = "40px";
      cursor.style.height = "40px";
      cursor.style.background = "transparent";
      cursor.style.border = "2px solid var(--accent)";
      cursor.style.transform = "translate(-50%, -50%)";
    });
    el.addEventListener("mousemove", (e) => {
      cursor.style.left = e.clientX + "px";
      cursor.style.top = e.clientY + "px";
    });
    el.addEventListener("mouseleave", () => {
      cursor.style.width = "14px";
      cursor.style.height = "14px";
      cursor.style.background = "var(--accent)";
      cursor.style.border = "none";
    });
  });

  function animateFollower() {
    const dx = mouseX - followerX;
    const dy = mouseY - followerY;
    followerX += dx * 0.15;
    followerY += dy * 0.15;
    follower.style.left = followerX + "px";
    follower.style.top = followerY + "px";
    requestAnimationFrame(animateFollower);
  }
  animateFollower();

  if (window.matchMedia("(pointer: coarse)").matches) {
    cursor.style.display = "none";
    follower.style.display = "none";
  }
})();

const observer = new IntersectionObserver(
  (entries) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting) {
        entry.target.classList.add("active");
      }
    });
  },
  { threshold: 0.12 }
);

document.querySelectorAll(".reveal").forEach((el) => observer.observe(el));

function initCounters() {
  const counters = document.querySelectorAll(".counter");
  const counterObserver = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          const el = entry.target;
          const target = +el.getAttribute("data-target");
          let current = 0;
          const increment = target / 70;
          const timer = setInterval(() => {
            current += increment;
            if (current >= target) {
              current = target;
              clearInterval(timer);
            }
            el.textContent = Math.floor(current);
          }, 16);
          counterObserver.unobserve(el);
        }
      });
    });
  };
  counters.forEach((c) => counterObserver.observe(c));
}
initCounters();

const navbar = document.getElementById("navbar");
const navLinks = document.getElementById("nav-links");
const navToggle = document.getElementById("nav-toggle");

window.addEventListener("scroll", () => {
  if (window.scrollY > 40) {
    navbar.classList.add("scrolled");
  } else {
    navbar.classList.remove("scrolled");
  }
});

navToggle.addEventListener("click", () => {
  const open = navLinks.classList.toggle("open");
  navToggle.setAttribute("aria-expanded", open);
});

document.querySelectorAll(".nav-links a").forEach((a) => {
  a.addEventListener("click", () => {
    navLinks.classList.remove("open");
    navToggle.setAttribute("aria-expanded", "false");
  });
});

function initTilt() {
  const cards = document.querySelectorAll(".tilt");
  cards.forEach((card) => {
    card.addEventListener("mousemove", (e) => {
      const rect = card.getBoundingClientRect();
      const x = e.clientX - rect.left;
      const y = e.clientY - rect.top;
      const centerX = rect.width / 2;
      const centerY = rect.height / 2;
      const rotateX = ((y - centerY) / centerY) * -4;
      const rotateY = ((x - centerX) / centerX) * 4;
      card.style.transform = `perspective(1000px) rotateX(${rotateX}deg) rotateY(${rotateY}deg) translateY(-8px)`;
    });
    card.addEventListener("mouseleave", () => {
      card.style.transform = "perspective(1000px) rotateX(0) rotateY(0) translateY(0)";
    });
  });
}
initTilt();

const form = document.getElementById("contact-form");
const submitBtn = document.getElementById("submit-btn");
const btnText = document.getElementById("btn-text");
const btnLoading = document.getElementById("btn-loading");
const formMessage = document.getElementById("form-message");

const FORMSPREE_ACTION = "";

function saveLocally(data) {
  try {
    const existing = JSON.parse(localStorage.getItem("arthurcorp_messages") || "[]");
    existing.push({ ...data, receivedAt: new Date().toISOString() });
    localStorage.setItem("arthurcorp_messages", JSON.stringify(existing));
  } catch (e) {
    console.warn("localStorage save failed:", e);
  }
}

function showMessage(text, kind) {
  formMessage.textContent = text;
  formMessage.className = `form-message ${kind}`;
  formMessage.style.display = "block";
  setTimeout(() => { formMessage.style.display = "none"; }, 8000);
}

if (form) {
  form.addEventListener("submit", async (e) => {
    e.preventDefault();

    const data = {
      name: form.name.value.trim(),
      email: form.email.value.trim(),
      project: form.project.value.trim(),
      priority: form.priority.value,
    };

    submitBtn.disabled = true;
    btnText.style.display = "none";
    btnLoading.style.display = "inline";
    showMessage("", "");

    let sent = false;

    if (FORMSPREE_ACTION) {
      try {
        const res = await fetch(FORMSPREE_ACTION, {
          method: "POST",
          headers: { "Content-Type": "application/json", Accept: "application/json" },
          body: JSON.stringify(data),
        });
        if (res.ok) {
          sent = true;
          showMessage("Message routed to Hermes. Arthur will review it shortly.", "success");
          form.reset();
        }
      } catch (err) {
        console.warn("Formspree send failed:", err);
      }
    }

    saveLocally(data);
    if (!sent) {
      showMessage("Saved locally — configure FORMSPREE_ACTION in js/app.js to forward to Hermes.", "error");
    }

    submitBtn.disabled = false;
    btnText.style.display = "inline";
    btnLoading.style.display = "none";
  });
}

(function initTheme() {
  const toggle = document.getElementById("theme-toggle");
  const html = document.documentElement;
  const sunIcon = toggle.querySelector(".theme-icon.sun");
  const moonIcon = toggle.querySelector(".theme-icon.moon");

  function setTheme(theme) {
    if (theme === "light") {
      html.classList.add("light-theme");
      sunIcon.style.display = "none";
      moonIcon.style.display = "block";
      localStorage.setItem("arthurcorp_theme", "light");
    } else {
      html.classList.remove("light-theme");
      sunIcon.style.display = "block";
      moonIcon.style.display = "none";
      localStorage.setItem("arthurcorp_theme", "dark");
    }
  }

  const saved = localStorage.getItem("arthurcorp_theme");
  if (saved === "light") {
    setTheme("light");
  } else if (saved === "dark") {
    setTheme("dark");
  } else if (window.matchMedia("(prefers-color-scheme: light)").matches) {
    setTheme("light");
  }

  toggle.addEventListener("click", () => {
    const isLight = html.classList.contains("light-theme");
    setTheme(isLight ? "dark" : "light");
  });
})();

(function initFaq() {
  const toggles = document.querySelectorAll(".faq-toggle");
  toggles.forEach((btn) => {
    btn.addEventListener("click", () => {
      const card = btn.closest(".faq-card");
      const answer = card.querySelector(".faq-answer");
      const isOpen = answer.classList.contains("open");
      // Close all other answers in this card's parent
      card.parentElement.querySelectorAll(".faq-answer.open").forEach((a) => {
        a.classList.remove("open");
        const otherBtn = a.previousElementSibling.querySelector(".faq-toggle");
        if (otherBtn) otherBtn.textContent = "▼";
      });
      if (!isOpen) {
        answer.classList.add("open");
        btn.textContent = "▲";
      } else {
        btn.textContent = "▼";
      }
    });
  });
})();

(function initNewsletter() {
  const form = document.getElementById("newsletter-form");
  const message = document.getElementById("newsletter-message");
  if (!form) return;

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const email = form.email.value.trim();
    try {
      const existing = JSON.parse(localStorage.getItem("arthurcorp_newsletter") || "[]");
      existing.push({ email, subscribedAt: new Date().toISOString() });
      localStorage.setItem("arthurcorp_newsletter", JSON.stringify(existing));
    } catch (err) {
      console.warn("localStorage save failed:", err);
    }
    message.textContent = "Subscribed to the ARTHURCORP Bulletin.";
    message.className = "form-message success";
    message.style.display = "block";
    form.reset();
    setTimeout(() => { message.style.display = "none"; }, 6000);
  });
})();

(function setActiveNav() {
  const path = window.location.pathname.split("/").pop() || "index.html";
  document.querySelectorAll(".nav-link").forEach((link) => {
    if (link.getAttribute("href") === path) {
      link.classList.add("active");
    }
  });
})();
