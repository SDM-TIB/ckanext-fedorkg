document.addEventListener('DOMContentLoaded', function () {
    const container = document.getElementById('fedorkg-translations');
    if (!container) {
        return;
    }
    const config = container.dataset;

    function csrfHeaders() {
        // CKAN >= 2.10 protects POST requests against CSRF; older versions do not offer a token
        const headers = {'Content-Type': 'application/json'};
        const fieldName = document.querySelector('meta[name="csrf_field_name"]');
        const token = fieldName ? document.querySelector('meta[name="' + fieldName.content + '"]') : null;
        if (token) {
            headers['X-CSRFToken'] = token.content;
        }
        return headers;
    }

    function readQuestions(textarea) {
        return textarea.value.split(/\r?\n/).map(function (line) {
            return line.trim();
        }).filter(function (line) {
            return line.length > 0;
        });
    }

    function showStatus(element, type, text) {
        element.textContent = text;
        element.className = 'fedorkg-translation-status alert alert-' + type;
    }

    async function suggestTranslation(button) {
        const sourceLang = button.dataset.sourceLang,
              targetLang = button.dataset.targetLang,
              source = document.getElementById(config.fieldPrefix + sourceLang),
              target = document.getElementById(config.fieldPrefix + targetLang),
              status = document.getElementById('fedorkg-translation-status-' + targetLang);

        const questions = readQuestions(source);
        if (questions.length === 0) {
            showStatus(status, 'warning', config.msgNoSource);
            return;
        }
        if (readQuestions(target).length > 0 && !window.confirm(config.msgConfirm)) {
            return;
        }

        button.disabled = true;
        showStatus(status, 'info', config.msgWorking);
        try {
            const res = await fetch(config.url, {
                method: 'POST',
                headers: csrfHeaders(),
                credentials: 'same-origin',
                body: JSON.stringify({source_lang: sourceLang, target_lang: targetLang, questions: questions})
            });
            let body = {};
            try {
                body = await res.json();
            } catch (err) {
                // not JSON, e.g., an error page; handled below
            }
            if (!res.ok || !Array.isArray(body.questions)) {
                showStatus(status, 'danger', body.error || config.msgError);
                return;
            }

            target.value = body.questions.join('\n');
            const warnings = body.warnings || {},
                  messages = [config.msgDone];
            if (warnings.keywords && warnings.keywords.length > 0) {
                messages.push(config.msgKeywords.replace('{lines}', warnings.keywords.join(', ')));
            }
            if (warnings.too_long && warnings.too_long.length > 0) {
                messages.push(config.msgLength.replace('{lines}', warnings.too_long.join(', ')));
            }
            showStatus(status, messages.length > 1 ? 'warning' : 'info', messages.join(' '));
        } catch (err) {
            console.error(err);
            showStatus(status, 'danger', config.msgError);
        } finally {
            button.disabled = false;
        }
    }

    container.querySelectorAll('.fedorkg-suggest-translation').forEach(function (button) {
        button.addEventListener('click', function () {
            suggestTranslation(button);
        });
    });
});
