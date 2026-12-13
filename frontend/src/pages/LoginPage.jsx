import { useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { BrandLogoIcon, EyeIcon, EyeOffIcon } from '../components/Icons';
import { useAuth } from '../context/AuthContext';

const ERR_INVALID_EMAIL = 'Please enter a valid work email address.';
const ERR_MISSING_PASSWORD = 'Please enter your password.';
const ERR_NETWORK =
  'Unable to reach the server. Check your connection and try again.';
const ERR_RATE_LIMIT =
  'Too many login attempts. Please wait a minute and try again.';
const ERR_INVALID_CREDENTIALS = 'Invalid email or password.';
const ERR_GENERIC = 'Something went wrong. Please try again.';

function isValidEmailFormat(value) {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value);
}

function getLoginErrorMessage(error) {
  if (!error.response) {
    return ERR_NETWORK;
  }
  const { status, data } = error.response;
  if (status === 401) {
    return data?.detail || ERR_INVALID_CREDENTIALS;
  }
  if (status === 429) {
    return ERR_RATE_LIMIT;
  }
  return ERR_GENERIC;
}

export default function LoginPage() {
  const navigate = useNavigate();
  const { login } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');
  const submittingRef = useRef(false);

  async function handleSubmit(event) {
    event.preventDefault();
    if (submittingRef.current) {
      return;
    }
    const trimmedEmail = email.trim();
    if (!trimmedEmail || !isValidEmailFormat(trimmedEmail)) {
      setErrorMessage(ERR_INVALID_EMAIL);
      setPassword('');
      return;
    }
    if (!password) {
      setErrorMessage(ERR_MISSING_PASSWORD);
      return;
    }

    submittingRef.current = true;
    setSubmitting(true);
    setErrorMessage('');
    try {
      await login(trimmedEmail, password);
      navigate('/', { replace: true });
    } catch (error) {
      setErrorMessage(getLoginErrorMessage(error));
      setPassword('');
      // Release the lock only on failure so a successful login stays locked until redirect.
      submittingRef.current = false;
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen grid grid-cols-1 lg:grid-cols-2">
      <section className="hidden lg:flex lg:flex-col lg:justify-between bg-primary text-white p-12">
        <div className="flex items-center gap-2.5 text-lg font-semibold">
          <BrandLogoIcon className="w-6 h-6" />
          <span>LeaveFlow</span>
        </div>

        <div className="max-w-md">
          <h2 className="text-4xl font-bold leading-tight">
            Manage leave, without the paperwork.
          </h2>
          <p className="mt-4 text-base text-indigo-100 leading-relaxed">
            Apply for leave, track approvals and check your balance in one
            place.
          </p>
        </div>

        <p className="text-sm text-indigo-100">
          Employee Leave &amp; Approval Workflow
        </p>
      </section>

      <main className="flex flex-col items-center justify-center p-6 sm:p-10 bg-page lg:bg-white">
        <div className="lg:hidden flex items-center gap-2 text-primary font-semibold text-xl mb-6">
          <BrandLogoIcon className="w-6 h-6" />
          <span>LeaveFlow</span>
        </div>

        <div className="w-full max-w-md bg-white rounded-card border border-slate-200 shadow-lg p-6 sm:p-8">
          <h1 className="text-2xl font-bold text-slate-900">Welcome back</h1>
          <p className="mt-1 text-sm text-slate-600">
            Sign in to your account to continue.
          </p>

          <form onSubmit={handleSubmit} noValidate className="mt-6 space-y-4">
            {errorMessage && (
              <div
                role="alert"
                className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
              >
                {errorMessage}
              </div>
            )}

            <div>
              <label
                htmlFor="work-email"
                className="block text-sm font-medium text-slate-800 mb-1.5"
              >
                Work email
              </label>
              <input
                id="work-email"
                name="email"
                type="email"
                autoComplete="email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                placeholder="name@company.com"
                disabled={submitting}
                className="w-full h-11 px-3.5 rounded-xl border border-slate-300 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-primary/30 focus:border-primary disabled:bg-slate-50"
              />
            </div>

            <div>
              <label
                htmlFor="password"
                className="block text-sm font-medium text-slate-800 mb-1.5"
              >
                Password
              </label>
              <div className="relative">
                <input
                  id="password"
                  name="password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  placeholder="Enter your password"
                  disabled={submitting}
                  className="w-full h-11 pl-3.5 pr-12 rounded-xl border border-slate-300 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-primary/30 focus:border-primary disabled:bg-slate-50"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  className="absolute right-0.5 top-1/2 -translate-y-1/2 w-11 h-11 flex items-center justify-center rounded-lg text-slate-500 hover:text-slate-700 cursor-pointer"
                >
                  {showPassword ? (
                    <EyeOffIcon className="w-4 h-4" />
                  ) : (
                    <EyeIcon className="w-4 h-4" />
                  )}
                </button>
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full h-12 rounded-xl bg-primary hover:bg-primary-hover text-white text-sm font-semibold transition-colors disabled:opacity-60 cursor-pointer"
            >
              {submitting ? 'Signing in...' : 'Sign in'}
            </button>
          </form>

          <p className="mt-5 text-center text-xs text-slate-500">
            Trouble signing in? Contact your HR team.
          </p>
        </div>
      </main>
    </div>
  );
}
