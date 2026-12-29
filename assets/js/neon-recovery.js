import { createAuthClient } from '@neon/auth';

const auth = createAuthClient(JSON.parse(document.getElementById('neon-auth-config').textContent));
const feedback = document.getElementById('recovery-status');
const form = document.getElementById('neon-recovery');

if (form) {
  let email;
  let availableAt = 0;
  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    const button = form.querySelector('button[type=submit]');
    const fields = new FormData(form);
    const reset = form.dataset.stage === 'reset';
    button.disabled = true;
    try {
      const result = reset
        ? await auth.emailOtp.resetPassword({ email, otp: fields.get('otp').trim(), password: fields.get('password') })
        : await auth.emailOtp.requestPasswordReset({ email: fields.get('email') });
      if (result.error) throw new Error(result.error.message || 'Unable to process your request.');
      if (reset) {
        form.hidden = true;
        feedback.textContent = 'Password updated. Sign in with your new password.';
      } else {
        email = fields.get('email');
        form.querySelector('[name=email]').readOnly = true;
        form.dataset.stage = 'reset';
        document.getElementById('reset-fields').hidden = false;
        form.querySelector('[name=otp]').required = true;
        form.querySelector('[name=password]').required = true;
        document.getElementById('resend-reset').hidden = false;
        button.textContent = 'Set new password';
        availableAt = Date.now() + 30000;
        feedback.textContent = 'If this email has an account, a reset code has been sent.';
      }
    } catch (error) {
      feedback.textContent = error.message || 'Please try again.';
    } finally {
      button.disabled = false;
    }
  });
  document.getElementById('resend-reset').addEventListener('click', async (event) => {
    if (Date.now() < availableAt) {
      feedback.textContent = 'Wait 30 seconds before requesting another code.';
      return;
    }
    availableAt = Date.now() + 30000;
    const button = event.currentTarget;
    button.disabled = true;
    try {
      const result = await auth.emailOtp.requestPasswordReset({ email });
      if (result.error) throw new Error(result.error.message || 'Unable to send a reset code.');
      feedback.textContent = 'If this email has an account, a new reset code has been sent.';
    } catch (error) {
      feedback.textContent = error.message || 'Please try again.';
    } finally {
      button.disabled = false;
    }
  });
} else {
  auth.signOut().then(result => {
    if (result.error) throw new Error('Unable to close the Neon session.');
    window.location.replace('/accounts/login/');
  }).catch(() => {
    feedback.textContent = 'You are signed out of Kanakku. Neon could not be reached. Close this browser session to finish signing out.';
  });
}
