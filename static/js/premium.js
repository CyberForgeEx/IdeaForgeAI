/* IdeaForge AI — Premium frontend interactions.
   No innerHTML usage; all dynamic text is written with textContent. */
(function () {
    'use strict';

    function csrfToken() {
        var meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.getAttribute('content') : '';
    }

    function showToast(message, category) {
        var stack = document.querySelector('.toast-stack');
        if (!stack) {
            stack = document.createElement('div');
            stack.className = 'toast-stack';
            document.body.appendChild(stack);
        }
        var tone = category || 'info';
        var iconClass = {
            success: 'bi bi-check-circle',
            danger: 'bi bi-exclamation-octagon',
            error: 'bi bi-exclamation-octagon',
            warning: 'bi bi-exclamation-triangle',
            info: 'bi bi-info-circle'
        }[tone] || 'bi bi-info-circle';

        var toast = document.createElement('div');
        toast.className = 'toast toast-' + tone;
        toast.setAttribute('role', 'status');

        var icon = document.createElement('i');
        icon.className = iconClass;

        var text = document.createElement('span');
        text.className = 'toast-message';
        text.textContent = message;

        var close = document.createElement('button');
        close.type = 'button';
        close.className = 'toast-close';
        close.setAttribute('aria-label', 'Dismiss');
        close.textContent = '\u00d7';
        close.addEventListener('click', function () { toast.remove(); });

        toast.appendChild(icon);
        toast.appendChild(text);
        toast.appendChild(close);
        stack.appendChild(toast);

        window.setTimeout(function () {
            if (toast.parentNode) {
                toast.remove();
            }
        }, 3200);
    }

    /* ---- Mobile navigation ---- */
    function initNav() {
        var toggle = document.querySelector('[data-nav-toggle]');
        var links = document.getElementById('primary-nav');
        if (!toggle || !links) return;
        toggle.addEventListener('click', function () {
            var open = links.classList.toggle('is-open');
            toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
        });
    }

    /* ---- Dismissable flash toasts ---- */
    function initFlash() {
        document.querySelectorAll('.toast').forEach(function (toast) {
            var close = toast.querySelector('.toast-close');
            if (close) {
                close.addEventListener('click', function () { toast.remove(); });
            }
        });
    }

    /* ---- Password visibility ---- */
    function initPasswordToggles() {
        document.querySelectorAll('[data-toggle-password]').forEach(function (btn) {
            btn.addEventListener('click', function () {
                var target = document.getElementById(btn.getAttribute('data-toggle-password'));
                if (!target) return;
                var showing = target.type === 'text';
                target.type = showing ? 'password' : 'text';
                btn.setAttribute('aria-label', showing ? 'Show password' : 'Hide password');
                var icon = btn.querySelector('i');
                if (icon) {
                    icon.className = showing ? 'bi bi-eye' : 'bi bi-eye-slash';
                }
            });
        });
    }

    /* ---- Confirmation prompts on delete forms ---- */
    function initConfirms() {
        document.querySelectorAll('form[data-confirm]').forEach(function (form) {
            form.addEventListener('submit', function (event) {
                if (!window.confirm(form.getAttribute('data-confirm'))) {
                    event.preventDefault();
                }
            });
        });
    }

    /* ---- Character counter ---- */
    function initCounters() {
        document.querySelectorAll('[data-counter]').forEach(function (field) {
            var output = document.querySelector(field.getAttribute('data-counter'));
            if (!output) return;
            var update = function () {
                output.textContent = String(field.value.length);
            };
            field.addEventListener('input', update);
            update();
        });
    }

    /* ---- Compare selection on My Ideas ---- */
    function initCompare() {
        var boxes = Array.prototype.slice.call(document.querySelectorAll('.idea-checkbox'));
        var compareBtn = document.getElementById('compare-btn');
        var countSpan = document.getElementById('selected-count');
        var selectAll = document.getElementById('select-all');
        if (!boxes.length || !compareBtn || !countSpan) return;

        function selected() {
            return boxes.filter(function (box) { return box.checked; });
        }

        function update() {
            var count = selected().length;
            countSpan.textContent = String(count);
            var valid = count >= 2 && count <= 4;
            compareBtn.disabled = !valid;
            compareBtn.classList.toggle('is-disabled', !valid);
            boxes.forEach(function (box) {
                var card = box.closest('.idea-card');
                if (card) {
                    card.classList.toggle('is-selected', box.checked);
                }
            });
            if (selectAll) {
                selectAll.checked = count > 0 && count === boxes.length;
                selectAll.indeterminate = count > 0 && count < boxes.length;
            }
        }

        boxes.forEach(function (box) {
            box.addEventListener('change', update);
        });

        if (selectAll) {
            selectAll.addEventListener('change', function () {
                boxes.forEach(function (box) { box.checked = selectAll.checked; });
                update();
            });
        }

        compareBtn.addEventListener('click', function () {
            var ids = selected().map(function (box) { return box.value; });
            if (ids.length < 2) {
                showToast('Please select at least 2 ideas to compare.', 'warning');
                return;
            }
            if (ids.length > 4) {
                showToast('You can compare up to 4 ideas at once.', 'warning');
                return;
            }
            var params = ids.map(function (id) { return 'ids=' + encodeURIComponent(id); }).join('&');
            window.location.href = '/compare?' + params;
        });

        update();
    }

    /* ---- Favorite toggle on idea detail ---- */
    function initFavorite() {
        var btn = document.getElementById('favorite-btn');
        if (!btn) return;
        var icon = document.getElementById('favorite-icon');
        var label = document.getElementById('favorite-text');

        function render(active) {
            btn.classList.toggle('is-active', active);
            btn.dataset.favorited = active ? 'true' : 'false';
            if (icon) {
                icon.className = active ? 'bi bi-star-fill' : 'bi bi-star';
            }
            if (label) {
                label.textContent = active ? 'Favorited' : 'Favorite';
            }
        }

        render(btn.dataset.favorited === 'true');

        btn.addEventListener('click', function () {
            var ideaId = btn.getAttribute('data-idea-id');
            if (!ideaId) return;
            btn.disabled = true;
            fetch('/idea/' + encodeURIComponent(ideaId) + '/favorite', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': csrfToken()
                }
            })
                .then(function (response) { return response.json(); })
                .then(function (data) {
                    if (data && data.success) {
                        render(Boolean(data.is_favorited));
                        showToast(data.message || 'Updated favorites.', 'success');
                    } else {
                        showToast((data && data.message) || 'Could not update favorites.', 'danger');
                    }
                })
                .catch(function () {
                    showToast('Network error while updating favorites.', 'danger');
                })
                .finally(function () {
                    btn.disabled = false;
                });
        });
    }

    /* ---- POML copy to clipboard ---- */
    function initPomlCopy() {
        var btn = document.getElementById('copy-btn');
        var content = document.getElementById('poml-content');
        if (!btn || !content) return;

        btn.addEventListener('click', function () {
            var value = content.value;
            var done = function () {
                showToast('POML copied to clipboard.', 'success');
            };
            var fallback = function () {
                content.focus();
                content.select();
                try {
                    var ok = document.execCommand('copy');
                    if (ok) {
                        done();
                    } else {
                        showToast('Press Ctrl+C to copy the selected POML.', 'warning');
                    }
                } catch (err) {
                    showToast('Press Ctrl+C to copy the selected POML.', 'warning');
                }
            };

            if (navigator.clipboard && navigator.clipboard.writeText) {
                navigator.clipboard.writeText(value).then(done).catch(fallback);
            } else {
                fallback();
            }
        });
    }

    /* ---- Evaluate form loading state ---- */
    function initEvaluateForm() {
        var form = document.querySelector('[data-evaluate-form]');
        if (!form) return;
        form.addEventListener('submit', function () {
            var btn = form.querySelector('[data-submit-label]');
            if (!btn) return;
            btn.disabled = true;
            var label = btn.querySelector('span');
            if (label) {
                label.textContent = 'Analyzing idea...';
            }
        });
    }

    document.addEventListener('DOMContentLoaded', function () {
        initNav();
        initFlash();
        initPasswordToggles();
        initConfirms();
        initCounters();
        initCompare();
        initFavorite();
        initPomlCopy();
        initEvaluateForm();
    });
})();
