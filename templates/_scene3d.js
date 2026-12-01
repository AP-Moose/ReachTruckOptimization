// 3D result view: racks drawn as boxes on a canvas, in an oblique projection
// that keeps aisles running left to right like the flat map. No libraries.
(function () {
    var canvas = document.getElementById('scene-canvas');
    var dataNode = document.getElementById('scene-data');
    if (!canvas || !dataNode || !canvas.getContext) { return; }

    var scene = JSON.parse(dataNode.textContent);
    var frame = document.getElementById('map-frame');
    var ctx = canvas.getContext('2d');

    var SKEW_X = 0.34;      // how far depth leans to the right
    var SKEW_Y = 0.52;      // how much depth rises on screen
    var RACK_HEIGHT = 1.25;
    var MAX_SCALE = 30;
    var READABLE_SCALE = 7;  // below this, racks blur together
    var OPENING_SCALE = 11;

    var css = getComputedStyle(document.documentElement);
    function token(name, fallback) {
        return (css.getPropertyValue(name) || '').trim() || fallback;
    }
    var COLORS = {
        ink: token('--ink', '#17201b'),
        muted: token('--muted', '#5f6f66'),
        path: token('--path', '#0f6b7a'),
        start: token('--start', '#19764f'),
        end: token('--end', '#b42318'),
        accent: token('--accent', '#d97706'),
        floor: '#f7f9f7',
        lane: '#eef2ef',
        top: '#ffffff',
        front: '#dbe2dd',
        side: '#c5cfc8',
        edge: '#aab6ae'
    };

    // Far racks first, then left to right, so nearer racks paint over them.
    var boxes = scene.boxes.slice().sort(function (a, b) {
        return (b[1] - a[1]) || (a[0] - b[0]);
    });
    var lastStop = scene.stops.length;

    var view = { scale: 12, ox: 0, oy: 0 };
    var size = { w: 0, h: 0 };
    var userMoved = false;
    var queued = false;

    function px(x, y, z) {
        return [view.ox + (x + z * SKEW_X) * view.scale, view.oy - (z * SKEW_Y + y) * view.scale];
    }

    function poly(points, fill, stroke) {
        ctx.beginPath();
        ctx.moveTo(points[0][0], points[0][1]);
        for (var i = 1; i < points.length; i++) { ctx.lineTo(points[i][0], points[i][1]); }
        ctx.closePath();
        if (fill) { ctx.fillStyle = fill; ctx.fill(); }
        if (stroke) { ctx.strokeStyle = stroke; ctx.stroke(); }
    }

    function stopColor(n) {
        return n === 1 ? COLORS.start : (n === lastStop ? COLORS.end : COLORS.path);
    }

    function drawBox(x, z, w, d, h, top, front, side, edge) {
        var x0 = x - w / 2, x1 = x + w / 2, z0 = z - d / 2, z1 = z + d / 2;
        poly([px(x1, 0, z0), px(x1, 0, z1), px(x1, h, z1), px(x1, h, z0)], side, edge);
        poly([px(x0, 0, z0), px(x1, 0, z0), px(x1, h, z0), px(x0, h, z0)], front, edge);
        poly([px(x0, h, z0), px(x1, h, z0), px(x1, h, z1), px(x0, h, z1)], top, edge);
    }

    function drawFloor() {
        var b = scene.bounds, pad = 2.5;
        poly([
            px(b.minX - pad, 0, b.minZ - 1), px(b.maxX + pad, 0, b.minZ - 1),
            px(b.maxX + pad, 0, b.maxZ + 1), px(b.minX - pad, 0, b.maxZ + 1)
        ], COLORS.floor, COLORS.edge);

        // Walkway strip down each aisle.
        ctx.lineWidth = 1;
        for (var i = 0; i < scene.aisles.length; i++) {
            var x = scene.aisles[i][1], len = scene.aisles[i][2];
            poly([px(x - 0.4, 0, -0.4), px(x + 0.4, 0, -0.4), px(x + 0.4, 0, len + 0.5), px(x - 0.4, 0, len + 0.5)], COLORS.lane, null);
        }
    }

    function drawAisleLabels() {
        var every = view.scale >= 9 ? 1 : (view.scale >= 4.5 ? 5 : 10);
        var fontSize = Math.max(10, Math.min(13, view.scale * 0.9));
        ctx.font = '700 ' + fontSize + 'px Arial, Helvetica, sans-serif';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.lineJoin = 'round';
        ctx.lineWidth = 3;
        ctx.strokeStyle = COLORS.floor;
        ctx.fillStyle = COLORS.ink;
        for (var i = 0; i < scene.aisles.length; i++) {
            var label = scene.aisles[i][0];
            if (every > 1 && Number(label) % every !== 0) { continue; }
            var p = px(scene.aisles[i][1], 0, -1.0);
            if (p[0] < -20 || p[0] > size.w + 20) { continue; }
            ctx.strokeText(label, p[0], p[1]);
            ctx.fillText(label, p[0], p[1]);
        }
    }

    function drawRacks() {
        var detailed = view.scale >= 7;
        var margin = 3 * view.scale;
        ctx.lineWidth = 1;
        ctx.lineJoin = 'round';
        for (var i = 0; i < boxes.length; i++) {
            var b = boxes[i];
            var p = px(b[0], 0, b[1]);
            if (p[0] < -margin || p[0] > size.w + margin || p[1] < -margin || p[1] > size.h + margin) { continue; }
            if (b[4]) {
                var color = stopColor(b[4]);
                drawBox(b[0], b[1], b[2], b[3], RACK_HEIGHT + 0.25, color, color, color, 'rgba(255,255,255,0.7)');
                continue;
            }
            drawBox(b[0], b[1], b[2], b[3], RACK_HEIGHT, COLORS.top, COLORS.front, COLORS.side, detailed ? COLORS.edge : null);
            if (view.scale >= 11) {
                // Beam line across the rack face.
                var left = px(b[0] - b[2] / 2, RACK_HEIGHT / 2, b[1] - b[3] / 2);
                var right = px(b[0] + b[2] / 2, RACK_HEIGHT / 2, b[1] - b[3] / 2);
                ctx.beginPath();
                ctx.moveTo(left[0], left[1]);
                ctx.lineTo(right[0], right[1]);
                ctx.strokeStyle = COLORS.edge;
                ctx.stroke();
            }
        }
    }

    function drawRoute() {
        if (scene.route.length < 2) { return; }
        function trace() {
            ctx.beginPath();
            for (var i = 0; i < scene.route.length; i++) {
                var p = px(scene.route[i][0], 0.05, scene.route[i][1]);
                if (i === 0) { ctx.moveTo(p[0], p[1]); } else { ctx.lineTo(p[0], p[1]); }
            }
        }
        var width = Math.max(3, Math.min(6, view.scale * 0.3));
        ctx.lineJoin = 'round';
        ctx.lineCap = 'round';
        trace();
        ctx.lineWidth = width + 3;
        ctx.strokeStyle = 'rgba(255,255,255,0.85)';
        ctx.stroke();
        trace();
        ctx.lineWidth = width;
        ctx.globalAlpha = 0.9;
        ctx.strokeStyle = COLORS.path;
        ctx.stroke();
        ctx.globalAlpha = 1;
    }

    function pill(text, cx, cy, fill, ring) {
        ctx.font = '700 12px Arial, Helvetica, sans-serif';
        var w = ctx.measureText(text).width + 14, h = 20, r = 10;
        var x = cx - w / 2, y = cy - h / 2;
        ctx.beginPath();
        ctx.moveTo(x + r, y);
        ctx.arcTo(x + w, y, x + w, y + h, r);
        ctx.arcTo(x + w, y + h, x, y + h, r);
        ctx.arcTo(x, y + h, x, y, r);
        ctx.arcTo(x, y, x + w, y, r);
        ctx.closePath();
        ctx.fillStyle = fill;
        ctx.fill();
        if (ring) { ctx.lineWidth = 2; ctx.strokeStyle = ring; ctx.stroke(); }
        ctx.fillStyle = '#ffffff';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText(text, cx, cy + 0.5);
    }

    function drawReaches() {
        for (var i = 0; i < scene.reaches.length; i++) {
            var r = scene.reaches[i];
            ctx.lineWidth = 1;
            drawBox(r.x, r.z, 0.62, 1.1, 0.8, '#f1a93b', COLORS.accent, '#b45309', 'rgba(255,255,255,0.8)');
            // Mast
            var base = px(r.x, 0.8, r.z + 0.35), tip = px(r.x, 2.3, r.z + 0.35);
            ctx.beginPath();
            ctx.moveTo(base[0], base[1]);
            ctx.lineTo(tip[0], tip[1]);
            ctx.lineWidth = Math.max(2, view.scale * 0.14);
            ctx.strokeStyle = COLORS.ink;
            ctx.stroke();
            pill(r.name, tip[0], tip[1] - 13, COLORS.accent, r.nearest ? COLORS.start : null);
        }
    }

    function drawYou() {
        if (!scene.you) { return; }
        var p = px(scene.you.x, 0.05, scene.you.z);
        ctx.beginPath();
        ctx.arc(p[0], p[1], 8, 0, Math.PI * 2);
        ctx.fillStyle = COLORS.ink;
        ctx.fill();
        ctx.lineWidth = 3;
        ctx.strokeStyle = '#ffffff';
        ctx.stroke();
        pill('You', p[0], p[1] + 21, COLORS.ink, null);
    }

    function drawPins() {
        ctx.font = '800 12px Arial, Helvetica, sans-serif';
        for (var i = 0; i < scene.stops.length; i++) {
            var s = scene.stops[i];
            var foot = px(s.x, RACK_HEIGHT + 0.25, s.z);
            var head = [foot[0], foot[1] - 20];
            var color = stopColor(s.n);
            ctx.beginPath();
            ctx.moveTo(foot[0], foot[1]);
            ctx.lineTo(head[0], head[1]);
            ctx.lineWidth = 2;
            ctx.strokeStyle = color;
            ctx.stroke();
            ctx.beginPath();
            ctx.arc(head[0], head[1], 11, 0, Math.PI * 2);
            ctx.fillStyle = color;
            ctx.fill();
            ctx.lineWidth = 2;
            ctx.strokeStyle = '#ffffff';
            ctx.stroke();
            ctx.fillStyle = '#ffffff';
            ctx.textAlign = 'center';
            ctx.textBaseline = 'middle';
            ctx.fillText(String(s.n), head[0], head[1] + 0.5);
        }
    }

    function draw() {
        queued = false;
        if (!size.w || !size.h) { return; }
        var ratio = window.devicePixelRatio || 1;
        ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
        ctx.clearRect(0, 0, size.w, size.h);
        drawFloor();
        drawRacks();
        drawRoute();
        drawAisleLabels();
        drawReaches();
        drawYou();
        drawPins();
    }

    function requestDraw() {
        if (queued) { return; }
        queued = true;
        window.requestAnimationFrame(draw);
    }

    function minScale() {
        var b = scene.bounds;
        return Math.max(1.5, (size.w - 16) / ((b.maxX - b.minX) + 8 + (b.maxZ - b.minZ) * SKEW_X));
    }

    // Frame the route, the nearest reach and you.
    function fit() {
        var points = [];
        scene.stops.forEach(function (s) { points.push([s.x, RACK_HEIGHT + 1.5, s.z], [s.x, 0, s.z]); });
        scene.route.forEach(function (p) { points.push([p[0], 0, p[1]]); });
        scene.reaches.forEach(function (r) { if (r.nearest) { points.push([r.x, 3.2, r.z], [r.x, 0, r.z]); } });
        if (scene.you) { points.push([scene.you.x, 0, scene.you.z]); }
        if (!points.length) { points.push([scene.bounds.minX, 0, 0], [scene.bounds.maxX, 0, 0]); }

        var minU = Infinity, maxU = -Infinity, minV = Infinity, maxV = -Infinity;
        points.forEach(function (p) {
            var u = p[0] + p[2] * SKEW_X, v = -(p[2] * SKEW_Y + p[1]);
            minU = Math.min(minU, u); maxU = Math.max(maxU, u);
            minV = Math.min(minV, v); maxV = Math.max(maxV, v);
        });
        var padX = 34, padTop = 30, padBottom = 44;
        var scale = Math.min(
            (size.w - padX * 2) / Math.max(maxU - minU, 4),
            (size.h - padTop - padBottom) / Math.max(maxV - minV, 4)
        );
        view.scale = Math.max(minScale(), Math.min(MAX_SCALE, scale));
        view.ox = size.w / 2 - ((minU + maxU) / 2) * view.scale;
        view.oy = (padTop + size.h - padBottom) / 2 - ((minV + maxV) / 2) * view.scale;
    }

    // Opening view: the whole route if it stays readable, otherwise the first stop
    // up close (drag or Fit to see the rest).
    function openingView() {
        fit();
        var first = scene.stops[0];
        if (view.scale >= READABLE_SCALE || !first) { return; }
        view.scale = Math.max(minScale(), OPENING_SCALE);
        view.ox = size.w / 2 - (first.x + first.z * SKEW_X) * view.scale;
        view.oy = size.h * 0.6 + (first.z * SKEW_Y) * view.scale;
    }

    function zoomAt(factor, cx, cy) {
        var next = Math.max(minScale(), Math.min(MAX_SCALE, view.scale * factor));
        var applied = next / view.scale;
        view.ox = cx - (cx - view.ox) * applied;
        view.oy = cy - (cy - view.oy) * applied;
        view.scale = next;
    }

    function moved() {
        if (!userMoved) {
            userMoved = true;
            frame.dispatchEvent(new CustomEvent('scene-moved'));
        }
        requestDraw();
    }

    function resize() {
        var rect = canvas.getBoundingClientRect();
        if (!rect.width || !rect.height) { return; }
        var ratio = window.devicePixelRatio || 1;
        var changed = rect.width !== size.w || rect.height !== size.h;
        size.w = rect.width;
        size.h = rect.height;
        canvas.width = Math.round(rect.width * ratio);
        canvas.height = Math.round(rect.height * ratio);
        if (changed && !userMoved) { openingView(); }
        requestDraw();
    }

    // Drag to pan, pinch to zoom.
    var pointers = {};
    function activePointers() {
        return Object.keys(pointers).map(function (id) { return pointers[id]; });
    }
    function local(event) {
        var rect = canvas.getBoundingClientRect();
        return { x: event.clientX - rect.left, y: event.clientY - rect.top };
    }

    canvas.addEventListener('pointerdown', function (event) {
        pointers[event.pointerId] = local(event);
        canvas.setPointerCapture(event.pointerId);
        canvas.classList.add('dragging');
    });
    canvas.addEventListener('pointermove', function (event) {
        var previous = pointers[event.pointerId];
        if (!previous) { return; }
        var current = local(event);
        var before = activePointers();
        if (before.length === 1) {
            view.ox += current.x - previous.x;
            view.oy += current.y - previous.y;
        } else if (before.length === 2) {
            var other = before[0] === previous ? before[1] : before[0];
            var oldGap = Math.hypot(previous.x - other.x, previous.y - other.y);
            var newGap = Math.hypot(current.x - other.x, current.y - other.y);
            if (oldGap > 0) { zoomAt(newGap / oldGap, (current.x + other.x) / 2, (current.y + other.y) / 2); }
            view.ox += (current.x - previous.x) / 2;
            view.oy += (current.y - previous.y) / 2;
        }
        pointers[event.pointerId] = current;
        moved();
    });
    ['pointerup', 'pointercancel'].forEach(function (type) {
        canvas.addEventListener(type, function (event) {
            delete pointers[event.pointerId];
            if (!activePointers().length) { canvas.classList.remove('dragging'); }
        });
    });
    // Trackpad pinch and ctrl+wheel zoom; a plain wheel still scrolls the page.
    canvas.addEventListener('wheel', function (event) {
        if (!event.ctrlKey && !event.metaKey) { return; }
        event.preventDefault();
        var at = local(event);
        zoomAt(Math.exp(-event.deltaY * 0.01), at.x, at.y);
        moved();
    }, { passive: false });

    document.querySelectorAll('.scene-controls button').forEach(function (button) {
        button.addEventListener('click', function () {
            var action = button.getAttribute('data-zoom');
            if (action === 'fit') {
                fit();
                requestDraw();
                return;
            }
            zoomAt(action === 'in' ? 1.35 : 1 / 1.35, size.w / 2, size.h / 2);
            requestDraw();
        });
    });

    window.addEventListener('resize', resize);
    window.routeScene = { show: resize };
})();
