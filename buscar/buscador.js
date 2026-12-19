// Buscador del blog: todo ocurre en el navegador, usando indice.json (lo genera _herramientas/generar_buscador.py).
(function () {
  var input = document.getElementById("buscador-pagina-q");
  var estado = document.getElementById("buscador-estado");
  var lista = document.getElementById("buscador-resultados");
  var entradas = [];

  function normalizar(s) {
    return (s || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
  }
  function escapar(s) {
    return s.replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; });
  }

  // Fragmento del texto alrededor de la primera coincidencia, con las palabras resaltadas.
  function fragmento(e, terminos) {
    var pos = -1;
    for (var i = 0; i < terminos.length && pos < 0; i++) pos = e.nx.indexOf(terminos[i]);
    var texto = e.x;
    if (pos < 0) return escapar(e.r);
    var ini = Math.max(0, pos - 90), fin = Math.min(texto.length, pos + 170);
    var trozo = texto.slice(ini, fin), trozoN = e.nx.slice(ini, fin);
    var marcas = [];
    terminos.forEach(function (t) {
      var j = trozoN.indexOf(t);
      while (j >= 0) { marcas.push([j, j + t.length]); j = trozoN.indexOf(t, j + t.length); }
    });
    marcas.sort(function (a, b) { return a[0] - b[0]; });
    var out = "", ult = 0;
    marcas.forEach(function (m) {
      if (m[0] < ult) return;
      out += escapar(trozo.slice(ult, m[0])) + "<mark>" + escapar(trozo.slice(m[0], m[1])) + "</mark>";
      ult = m[1];
    });
    out += escapar(trozo.slice(ult));
    return (ini > 0 ? "…" : "") + out + (fin < texto.length ? "…" : "");
  }

  function buscar() {
    var q = input.value.trim();
    var terminos = normalizar(q).split(/\s+/).filter(function (t) { return t.length > 1; });
    var url = q ? "?q=" + encodeURIComponent(q) : location.pathname;
    history.replaceState(null, "", url);
    lista.innerHTML = "";
    if (!terminos.length) {
      estado.textContent = entradas.length + " artículos. Escribí arriba para buscar.";
      return;
    }
    var res = [];
    entradas.forEach(function (e) {
      var puntos = 0;
      for (var i = 0; i < terminos.length; i++) {
        var t = terminos[i], p = 0;
        if (e.nt.indexOf(t) >= 0) p += 10;
        if (e.nc.indexOf(t) >= 0) p += 5;
        if (e.nx.indexOf(t) >= 0) p += 1;
        if (!p) return; // tienen que aparecer todas las palabras
        puntos += p;
      }
      res.push([puntos, e]);
    });
    res.sort(function (a, b) { return b[0] - a[0] || (a[1].d < b[1].d ? 1 : -1); });
    estado.textContent = res.length
      ? res.length + (res.length === 1 ? " artículo encontrado" : " artículos encontrados")
      : "No encontré artículos con esas palabras.";
    lista.innerHTML = res.map(function (r) {
      var e = r[1];
      return '<li class="buscador-resultado">' +
        (e.i ? '<a class="buscador-img" href="../' + escapar(e.u) + '"><img loading="lazy" alt="" src="../' + escapar(e.i) + '"></a>' : "") +
        '<div><h2><a href="../' + escapar(e.u) + '">' + escapar(e.t) + "</a></h2>" +
        '<p class="buscador-meta">' + escapar(e.f) + (e.c.length ? " · " + escapar(e.c.join(", ")) : "") + "</p>" +
        "<p>" + fragmento(e, terminos) + "</p></div></li>";
    }).join("");
  }

  var espera;
  input.addEventListener("input", function () { clearTimeout(espera); espera = setTimeout(buscar, 120); });

  var q = new URLSearchParams(location.search).get("q");
  if (q) input.value = q;

  fetch("indice.json")
    .then(function (r) { return r.json(); })
    .then(function (datos) {
      entradas = datos.map(function (e) {
        e.nt = normalizar(e.t); e.nc = normalizar(e.c.join(" ")); e.nx = normalizar(e.x);
        return e;
      });
      buscar();
    })
    .catch(function () { estado.textContent = "No se pudo cargar el buscador."; });
})();
