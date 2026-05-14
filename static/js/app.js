(function () {
    function setupPopovers() {
        document.querySelectorAll('[data-bs-toggle="popover"]').forEach(function (element) {
            new bootstrap.Popover(element, { html: true, trigger: 'hover focus' });
        });
    }

    function setupIdleRedirect() {
        var body = document.body;
        if (!body || body.dataset.idleEnabled !== '1' || !body.dataset.idleUrl) {
            return;
        }

        var timeoutMs = Number(body.dataset.idleMs || 30000);
        var timer = null;
        var resetTimer = function () {
            window.clearTimeout(timer);
            timer = window.setTimeout(function () {
                window.location.href = body.dataset.idleUrl;
            }, timeoutMs);
        };

        ['click', 'mousemove', 'keydown', 'scroll', 'touchstart'].forEach(function (eventName) {
            document.addEventListener(eventName, resetTimer, { passive: true });
        });
        resetTimer();
    }

    function setupAutoRedirect() {
        var redirectElement = document.querySelector('[data-auto-redirect-url]');
        if (!redirectElement) {
            return;
        }

        var timeoutMs = Number(redirectElement.dataset.autoRedirectMs || 30000);
        window.setTimeout(function () {
            window.location.href = redirectElement.dataset.autoRedirectUrl;
        }, timeoutMs);
    }

    function setupCancelProjectForm() {
        var confirmButton = document.getElementById('confirmCancelButton');
        var cancelForm = document.getElementById('cancelForm');
        var fileInput = document.getElementById('evidenceFile');
        var confirmModalElement = document.getElementById('confirmCancelModal');
        var warningModalElement = document.getElementById('evidenceWarningModal');

        if (!confirmButton || !cancelForm || !fileInput || !confirmModalElement || !warningModalElement) {
            return;
        }

        confirmButton.addEventListener('click', function () {
            if (!fileInput.files.length) {
                var confirmModal = bootstrap.Modal.getInstance(confirmModalElement);
                if (confirmModal) {
                    confirmModal.hide();
                }
                new bootstrap.Modal(warningModalElement).show();
                return;
            }
            cancelForm.submit();
        });
    }

    function setupAutoSubmitFilters() {
        document.querySelectorAll('[data-submit-on-change]').forEach(function (element) {
            element.addEventListener('change', function () {
                var form = element.closest('form');
                if (form) {
                    form.submit();
                }
            });
        });
    }

    function setupConfirmForms() {
        document.querySelectorAll('form[data-confirm]').forEach(function (form) {
            form.addEventListener('submit', function (event) {
                if (!window.confirm(form.dataset.confirm)) {
                    event.preventDefault();
                }
            });
        });
    }

    document.addEventListener('DOMContentLoaded', function () {
        setupPopovers();
        setupIdleRedirect();
        setupAutoRedirect();
        setupCancelProjectForm();
        setupAutoSubmitFilters();
        setupConfirmForms();
    });
})();
