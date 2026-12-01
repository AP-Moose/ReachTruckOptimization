// Map frame behaviour: Map / 3D toggle, drag-to-pan on the flat map, drag hint.
(function () {
    var frame = document.getElementById('map-frame');
    var flat = document.getElementById('flat-map');
    if (!frame || !flat) { return; }

    var STORAGE_KEY = 'route-map-view';
    var buttons = document.querySelectorAll('.view-toggle button');
    var views = frame.querySelectorAll('.map-view');

    function markTouched() {
        frame.classList.add('touched');
    }

    function centerFlatMap() {
        var x = parseFloat(flat.getAttribute('data-focus-x')) || 0;
        var y = parseFloat(flat.getAttribute('data-focus-y')) || 0;
        flat.scrollLeft = Math.max(0, x - flat.clientWidth / 2);
        flat.scrollTop = Math.max(0, y - flat.clientHeight / 2);
    }

    function show(name) {
        views.forEach(function (view) {
            view.hidden = view.getAttribute('data-view') !== name;
        });
        buttons.forEach(function (button) {
            button.setAttribute('aria-pressed', String(button.getAttribute('data-view') === name));
        });
        if (name === 'scene' && window.routeScene) {
            window.routeScene.show();
        }
        try { localStorage.setItem(STORAGE_KEY, name); } catch (error) { /* private mode */ }
    }

    buttons.forEach(function (button) {
        button.addEventListener('click', function () {
            show(button.getAttribute('data-view'));
        });
    });

    // Mouse drag pans the flat map. Touch already pans it natively.
    var drag = null;
    flat.addEventListener('pointerdown', function (event) {
        if (event.pointerType !== 'mouse' || event.button !== 0) { return; }
        drag = { x: event.clientX, y: event.clientY, left: flat.scrollLeft, top: flat.scrollTop };
        flat.setPointerCapture(event.pointerId);
        flat.classList.add('dragging');
    });
    flat.addEventListener('pointermove', function (event) {
        if (!drag) { return; }
        flat.scrollLeft = drag.left - (event.clientX - drag.x);
        flat.scrollTop = drag.top - (event.clientY - drag.y);
    });
    ['pointerup', 'pointercancel'].forEach(function (type) {
        flat.addEventListener(type, function () {
            drag = null;
            flat.classList.remove('dragging');
        });
    });

    var saved = null;
    try { saved = localStorage.getItem(STORAGE_KEY); } catch (error) { /* private mode */ }
    show(saved === 'scene' ? 'scene' : 'flat');
    centerFlatMap();

    // The hint fades once the map has been moved by hand.
    window.setTimeout(function () {
        flat.addEventListener('scroll', markTouched, { passive: true, once: true });
    }, 300);
    frame.addEventListener('scene-moved', markTouched, { once: true });
})();
