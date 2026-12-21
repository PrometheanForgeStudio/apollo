// Fills the star count on every "Star on GitHub" button (a[data-star="owner/repo"]) from the public GitHub API.
// The link works without it; if the request fails or is rate-limited the count stays hidden.
(function () {
  function text(n) {
    return n >= 1000 ? (n / 1000).toFixed(n >= 10000 ? 0 : 1).replace(/\.0$/, "") + "k" : String(n)
  }
  function show(repo, n) {
    document.querySelectorAll('[data-star="' + repo + '"] .count').forEach(function (el) {
      el.textContent = text(n)
      el.hidden = false
    })
  }
  var repos = {}
  document.querySelectorAll("[data-star]").forEach(function (el) { repos[el.getAttribute("data-star")] = 1 })
  Object.keys(repos).forEach(function (repo) {
    var key = "stars:" + repo
    try {
      var c = JSON.parse(sessionStorage.getItem(key) || "null")
      if (c && Date.now() - c.t < 600000) return show(repo, c.n)
    } catch (e) {}
    fetch("https://api.github.com/repos/" + repo, { headers: { Accept: "application/vnd.github+json" } })
      .then(function (r) { return r.ok ? r.json() : Promise.reject() })
      .then(function (d) {
        if (typeof d.stargazers_count !== "number") return
        try { sessionStorage.setItem(key, JSON.stringify({ n: d.stargazers_count, t: Date.now() })) } catch (e) {}
        show(repo, d.stargazers_count)
      })
      .catch(function () {})
  })
})()
