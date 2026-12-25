/* Loaded in the head, before anything is drawn: the look the person chose (Settings, How it looks). */
try { if (localStorage.getItem("dhriti_look") === "paper") document.documentElement.dataset.look = "paper"; } catch (_) { /* no storage: night */ }
