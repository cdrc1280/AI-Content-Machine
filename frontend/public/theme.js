// Runs before the first paint so a saved theme never flashes. Kept as a file because the CSP blocks inline scripts.
const theme = localStorage.getItem("theme");
if (theme === "light" || theme === "dark") document.documentElement.dataset.theme = theme;
