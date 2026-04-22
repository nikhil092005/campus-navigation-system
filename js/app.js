document.addEventListener("DOMContentLoaded", function () {
  var pathLayerGroup = L.layerGroup().addTo(window.map);

  fetch("chandigarh_nodes_edges.json")
    .then(function (response) {
      if (!response.ok) throw new Error("Failed to load campus data.");
      return response.json();
    })
    .then(function (data) {
      var nodesById = {};
      data.nodes.forEach(function (node) {
        nodesById[node.id] = node;
      });

      var nodesByName = {};
      data.nodes.forEach(function (node) {
        var name = (node.name || "").trim();
        if (name) {
          if (!nodesByName[name]) nodesByName[name] = [];
          nodesByName[name].push(node);
        }
      });

      var locationMarkers = Object.entries(nodesByName).map(function (entry) {
        var name = entry[0];
        var nodes = entry[1];
        return {
          name: name,
          lat: nodes.reduce(function (s, n) {
            return s + n.lat;
          }, 0) / nodes.length,
          lng: nodes.reduce(function (s, n) {
            return s + n.lng;
          }, 0) / nodes.length,
        };
      });

      locationMarkers.forEach(function (loc) {
        L.marker([loc.lat, loc.lng]).bindPopup(loc.name).addTo(window.map);
      });

      var startSelect = document.getElementById("start");
      var endSelect = document.getElementById("end");

      locationMarkers.forEach(function (loc) {
        var option = document.createElement("option");
        option.value = loc.name;
        option.text = loc.name;
        startSelect.add(option.cloneNode(true));
        endSelect.add(option);
      });

      var edgeLayerGroup = L.layerGroup().addTo(window.map);
      data.edges.forEach(function (edge) {
        var fromNode = nodesById[edge.from];
        var toNode = nodesById[edge.to];
        if (fromNode && toNode) {
          L.polyline(
            [
              [fromNode.lat, fromNode.lng],
              [toNode.lat, toNode.lng],
            ],
            { color: "#aaa", weight: 2, opacity: 0.5, dashArray: "5,8" }
          ).addTo(edgeLayerGroup);
        }
      });

      function runPathfinding() {
        var startName = startSelect.value;
        var endName = endSelect.value;
        var algorithm = document.getElementById("algorithm").value;
        var accessibility = document.getElementById("accessibility").checked;

        if (!startName || !endName || !algorithm) return;

        if (startName === endName) {
          alert("Start and end locations cannot be the same.");
          return;
        }

        var algoSelect = document.getElementById("algorithm");
        var algoName = algoSelect.options[algoSelect.selectedIndex].text;

        var payload = {
          start: startName,
          end: endName,
          algorithm: algorithm,
          accessibility: accessibility,
        };

        fetch("/api/find-route", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        })
          .then(function (r) {
            return r.json().then(function (body) {
              return { ok: r.ok, status: r.status, body: body };
            });
          })
          .then(function (out) {
            if (!out.ok) {
              pathLayerGroup.clearLayers();
              updateResultsPanel(
                algoName,
                null,
                0,
                0
              );
              alert(out.body.error || "Request failed (" + out.status + ").");
              return;
            }
            var res = out.body;
            if (res.found && res.path_points && res.path_points.length) {
              drawPathFromPoints(res.path_points);
              updateResultsPanel(
                algoName,
                res.distance_m,
                res.time_ms,
                res.nodes_visited
              );
            } else {
              pathLayerGroup.clearLayers();
              updateResultsPanel(
                algoName,
                null,
                res.time_ms,
                res.nodes_visited
              );
              alert("No path found between the selected locations.");
            }
          })
          .catch(function (err) {
            console.error("Route request error:", err);
            pathLayerGroup.clearLayers();
            alert(
              "Could not reach the server. Run the Python app (e.g. python app.py) and open the site from that server."
            );
          });
      }

      document.getElementById("findRoute").addEventListener("click", runPathfinding);

      ["start", "end", "algorithm"].forEach(function (id) {
        document.getElementById(id).addEventListener("change", function () {
          if (startSelect.value && endSelect.value && document.getElementById("algorithm").value) {
            runPathfinding();
          }
        });
      });

      document.getElementById("accessibility").addEventListener("change", function () {
        if (startSelect.value && endSelect.value && document.getElementById("algorithm").value) {
          runPathfinding();
        }
      });
    })
    .catch(function (err) {
      console.error("Initialization error:", err);
      alert("Failed to load campus data. Check the console for details.");
    });

  function drawPathFromPoints(pathPoints) {
    pathLayerGroup.clearLayers();

    var latlngs = pathPoints.map(function (p) {
      return [p.lat, p.lng];
    });

    L.polyline(latlngs, {
      color: "#2563eb",
      weight: 5,
      opacity: 0.85,
    }).addTo(pathLayerGroup);

    var first = pathPoints[0];
    L.circleMarker([first.lat, first.lng], {
      radius: 10,
      color: "#16a34a",
      fillColor: "#22c55e",
      fillOpacity: 0.9,
      weight: 2,
    })
      .bindPopup("<strong>Start:</strong> " + (first.name || "Node " + first.id))
      .addTo(pathLayerGroup);

    var last = pathPoints[pathPoints.length - 1];
    L.circleMarker([last.lat, last.lng], {
      radius: 10,
      color: "#dc2626",
      fillColor: "#ef4444",
      fillOpacity: 0.9,
      weight: 2,
    })
      .bindPopup("<strong>End:</strong> " + (last.name || "Node " + last.id))
      .addTo(pathLayerGroup);

    window.map.fitBounds(L.polyline(latlngs).getBounds().pad(0.2));
  }

  function updateResultsPanel(algoName, distance, timeMs, nodesVisited) {
    document.getElementById("resultAlgo").textContent = algoName;
    document.getElementById("resultDist").textContent =
      distance == null || distance === Infinity
        ? "N/A"
        : distance.toFixed(2) + " m";
    document.getElementById("resultTime").textContent = timeMs.toFixed(3) + " ms";
    document.getElementById("resultVisited").textContent = nodesVisited;
  }
});
