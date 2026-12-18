document.addEventListener('DOMContentLoaded', () => {
    const form = document.getElementById('application-form');
    if (!form) return;

    const fields = [
        { id: 'fullName', name: 'Full Name', validate: val => val.trim().length >= 2 },
        { id: 'email', name: 'Business Email', validate: val => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(val) },
        { id: 'company', name: 'Company Name', validate: val => val.trim().length >= 2 },
        { id: 'industry', name: 'Industry Sector', validate: val => val !== '' },
        { id: 'service', name: 'Service Line', validate: val => val !== '' },
        { id: 'terms', name: 'Terms & Privacy Agreement', isCheckbox: true, validate: checked => checked }
    ];

    // Shown if something unexpected stops the form from being checked.
    const showFormError = () => {
        const alert = document.getElementById('form-error-alert');
        if (alert) {
            alert.classList.remove('hidden');
            alert.scrollIntoView({ behavior: 'smooth', block: 'center' });
        }
    };

    form.addEventListener('submit', (e) => {
        e.preventDefault();
        document.getElementById('form-error-alert')?.classList.add('hidden');
        let isValid = true;

        try {
            fields.forEach(field => {
                const input = document.getElementById(field.id);
                // A missing field must not crash the whole form.
                if (!input) return;
                const errorElem = document.getElementById(`${field.id}-error`);
                const value = field.isCheckbox ? input.checked : (input.value ?? '');

                if (!field.validate(value)) {
                    isValid = false;
                    input.classList.add('border-rose-500');
                    input.setAttribute('aria-invalid', 'true');
                    if (errorElem) {
                        errorElem.textContent = field.isCheckbox
                            ? 'You must accept the terms to proceed.'
                            : `Please enter a valid ${field.name.toLowerCase()}.`;
                        errorElem.classList.remove('hidden');
                    }
                } else {
                    input.classList.remove('border-rose-500');
                    input.removeAttribute('aria-invalid');
                    errorElem?.classList.add('hidden');
                }
            });
        } catch {
            showFormError();
            return;
        }

        if (isValid) {
            document.getElementById('success-alert')?.classList.remove('hidden');
            form.reset();
            window.scrollTo({ top: 0, behavior: 'smooth' });
        } else {
            // Move focus to the first field that needs fixing.
            form.querySelector('[aria-invalid="true"]')?.focus();
        }
    });
});
