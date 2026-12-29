import { createAuthClient } from '@neon/auth';

const form = document.querySelector('[data-neon-auth]');
const config = JSON.parse(document.getElementById('neon-auth-config').textContent);
const auth = createAuthClient(config);
const status = document.getElementById('auth-status');
const submit = form.querySelector('button[type=submit]');
const verification = document.getElementById('email-verification');
const resend = document.getElementById('resend-otp');
let pendingCredentials = null;
let resendAvailableAt = 0;
let resendTimer;

function updateResendButton() {
  const seconds = Math.max(0, Math.ceil((resendAvailableAt - Date.now()) / 1000));
  resend.disabled = seconds > 0;
  resend.textContent = seconds > 0 ? `Resend code in ${seconds}s` : 'Resend code';
  if (seconds === 0) clearInterval(resendTimer);
}

async function sendVerificationCode() {
  resendAvailableAt = Date.now() + 30000;
  updateResendButton();
  clearInterval(resendTimer);
  resendTimer = setInterval(updateResendButton, 1000);
  const sent = await auth.emailOtp.sendVerificationOtp({
    email: pendingCredentials.email, type: 'email-verification',
  });
  if (sent.error) throw new Error(sent.error.message || 'Unable to send verification code.');
}

resend.addEventListener('click', async () => {
  if (!pendingCredentials || Date.now() < resendAvailableAt) return;
  status.textContent = 'Sending a new code…';
  try {
    await sendVerificationCode();
    verification.querySelector('input[name=otp]').value = '';
    status.textContent = 'A new code has been sent. Use the latest code in your email.';
  } catch (error) {
    status.textContent = error.message || 'Unable to resend the code. Please try again.';
  }
});

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  submit.disabled = true;
  status.textContent = '';
  try {
    const fields = new FormData(form);
    const email = fields.get('email');
    const password = fields.get('password');
    const signup = form.dataset.neonAuth === 'signup';
    const result = signup
      ? await auth.signUp.email({ email, password, name: fields.get('name') })
      : await auth.signIn.email({ email, password });
    if (result.error) throw new Error(result.error.message || 'Unable to sign in.');
    const session = await auth.getSession({ query: { disableCookieCache: true }, fetchOptions: { cache: "no-store" } });
    if (session.error) throw new Error('Unable to retrieve your session.');
    if (!session.data?.user?.emailVerified) {
      pendingCredentials = { email, password };
      verification.hidden = false;
      form.dataset.neonAuth = 'signin';
      await sendVerificationCode();
      status.textContent = 'Enter the verification code sent to your email.';
      return;
    }
    const tokenResult = await auth.token();
    if (tokenResult.error || !tokenResult.data?.token) throw new Error('Unable to verify your identity.');
    const response = await fetch('/accounts/neon/session/', {
      method: 'POST', credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': fields.get('csrfmiddlewaretoken') },
      body: JSON.stringify({ next: fields.get('next'), token: tokenResult.data.token, business_name: fields.get('business_name'), existing_password: fields.get('existing_password') || '' }),
    });
    const linked = await response.json();
    if (linked.link_required) document.getElementById('existing-account').hidden = false;
    if (!response.ok) throw new Error(linked.error || 'Unable to open your workspace.');
    window.location.assign(linked.redirect);
  } catch (error) {
    status.textContent = error.message || 'Sign-in failed. Please try again.';
  } finally {
    submit.disabled = false;
  }
});

verification.addEventListener('submit', async (event) => {
  event.preventDefault();
  if (!pendingCredentials) {
    verification.hidden = true;
    status.textContent = 'Sign in or create an account before verifying your email.';
    return;
  }
  const button = verification.querySelector('button[type=submit]');
  button.disabled = true;
  try {
    const result = await auth.emailOtp.verifyEmail({
      email: pendingCredentials.email,
      otp: new FormData(verification).get('otp').trim(),
    });
    if (result.error) throw new Error(result.error.message || 'Verification failed.');
    verification.hidden = true;
    form.dataset.neonAuth = 'signin';
    form.requestSubmit();
  } catch (error) {
    status.textContent = error.message || 'Verification failed.';
  } finally {
    button.disabled = false;
  }
});
