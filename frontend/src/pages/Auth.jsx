import React, { useState, useContext } from 'react';
import { AuthContext } from '../context/AuthContext';
import { User, Mail, Lock, Phone, KeyRound, CheckCircle2, ArrowLeft } from 'lucide-react';

export default function Auth({ onAuthSuccess }) {
  const { login, requestOtp, verifyOtp, loginWithGoogle } = useContext(AuthContext);
  const [isLogin, setIsLogin] = useState(true);

  // Form inputs
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [phoneNumber, setPhoneNumber] = useState('');
  const [password, setPassword] = useState('');

  // Email OTP verification state
  const [otpStep, setOtpStep] = useState(false);
  const [otpCode, setOtpCode] = useState('');
  const [otpToken, setOtpToken] = useState('');
  const [otpNotice, setOtpNotice] = useState('');
  const [previewOtp, setPreviewOtp] = useState('');
  const [accountSyncToken, setAccountSyncToken] = useState('');

  // UI feedback state
  const [error, setError] = useState('');
  const [successMsg, setSuccessMsg] = useState('');
  const [loading, setLoading] = useState(false);

  const handleLoginSubmit = async (e) => {
    e.preventDefault();
    if (!email || !password) return;

    setError('');
    setSuccessMsg('');
    setLoading(true);

    try {
      await login(email.trim(), password, accountSyncToken || null);
      setAccountSyncToken('');
      onAuthSuccess();
    } catch (err) {
      setError(err.message || 'Authentication failed. Please verify credentials.');
    } finally {
      setLoading(false);
    }
  };

  const handleRequestOtp = async (e) => {
    if (e) e.preventDefault();
    if (!name.trim() || !email.trim() || !phoneNumber.trim() || password.length < 6) {
      setError('Please enter your Full Name, Email ID, Phone Number, and Password (min 6 characters).');
      return;
    }

    setError('');
    setSuccessMsg('');
    setLoading(true);

    try {
      const res = await requestOtp(email.trim(), password, name.trim(), phoneNumber.trim());
      setOtpToken(res.otp_token || '');
      setOtpNotice(res.message || `OTP sent to ${email.trim()}`);
      setPreviewOtp(res.preview_otp || '');
      setOtpCode('');
      setOtpStep(true);
    } catch (err) {
      setError(err.message || 'Could not send verification OTP.');
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyOtp = async (e) => {
    e.preventDefault();
    if (!otpCode.trim()) return;

    setError('');
    setLoading(true);

    try {
      const res = await verifyOtp(email.trim(), otpCode.trim(), otpToken);
      setOtpStep(false);
      setOtpCode('');
      setPreviewOtp('');
      setOtpToken('');
      setAccountSyncToken(res.account_sync_token || '');
      setPassword('');
      setIsLogin(true);
      setSuccessMsg(
        res.message || 'Email verified and account created! Now sign in with your Email ID and Password.'
      );
    } catch (err) {
      setError(err.message || 'Invalid or expired OTP.');
    } finally {
      setLoading(false);
    }
  };

  const handleGoogleMock = async () => {
    setError('');
    setLoading(true);
    try {
      await loginWithGoogle('user@gmail.com', 'Alex Mercer');
      onAuthSuccess();
    } catch (err) {
      setError(err.message || 'Google Login failed.');
    } finally {
      setLoading(false);
    }
  };

  const switchMode = (loginMode) => {
    setIsLogin(loginMode);
    setOtpStep(false);
    setError('');
    setSuccessMsg('');
  };

  return (
    <div className="max-w-md w-full mx-auto py-10 px-4 flex flex-col justify-center min-h-[80vh]">
      <div className="glass-panel p-8 rounded-3xl border border-teal-900/40 space-y-6">
        {/* Mode Tabs */}
        <div className="grid grid-cols-2 gap-2 p-1 rounded-2xl bg-slate-950/70 border border-teal-900/40">
          <button
            type="button"
            onClick={() => switchMode(true)}
            className={`py-2 rounded-xl text-xs font-extrabold transition ${
              isLogin
                ? 'bg-gradient-to-r from-emerald-500 to-cyan-500 text-slate-950 shadow'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            Sign In
          </button>
          <button
            type="button"
            onClick={() => switchMode(false)}
            className={`py-2 rounded-xl text-xs font-extrabold transition ${
              !isLogin
                ? 'bg-gradient-to-r from-emerald-500 to-cyan-500 text-slate-950 shadow'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            Create Account
          </button>
        </div>

        {/* Header */}
        <div className="text-center space-y-1.5">
          <h2 className="text-2xl font-black text-slate-100">
            {isLogin
              ? 'Sign In to PriceVision'
              : otpStep
              ? 'Verify Email OTP'
              : 'Create New Account'}
          </h2>
          <p className="text-xs text-slate-400">
            {isLogin
              ? 'Log in with your Email ID & Password to view your Visited List, Search History & Orders.'
              : otpStep
              ? `Enter the 6-digit OTP sent to ${email}`
              : 'Enter your Name, Email ID, Phone Number & Password. We will verify your email with an OTP.'}
          </p>
        </div>

        {/* Alerts */}
        {successMsg && (
          <div className="p-3.5 bg-emerald-950/35 border border-emerald-500/40 rounded-xl text-xs text-emerald-300 font-semibold flex items-start gap-2">
            <CheckCircle2 size={15} className="shrink-0 mt-0.5 text-emerald-400" />
            <span>{successMsg}</span>
          </div>
        )}

        {error && (
          <div className="p-3 bg-rose-950/25 border border-rose-500/35 rounded-xl text-xs text-rose-400 font-semibold text-center">
            {error}
          </div>
        )}

        {/* LOGIN FORM */}
        {isLogin && (
          <form onSubmit={handleLoginSubmit} className="space-y-4">
            <div className="relative">
              <input
                type="email"
                value={email}
                onChange={e => setEmail(e.target.value)}
                placeholder="Email ID"
                className="w-full bg-slate-950/80 border border-teal-900/50 focus:border-emerald-400 rounded-xl px-4 py-3 pl-10 text-xs text-slate-200 placeholder-slate-500 outline-none transition"
                required
              />
              <Mail className="absolute left-3.5 top-3.5 text-teal-500/70" size={14} />
            </div>

            <div className="relative">
              <input
                type="password"
                value={password}
                onChange={e => setPassword(e.target.value)}
                placeholder="Password"
                className="w-full bg-slate-950/80 border border-teal-900/50 focus:border-emerald-400 rounded-xl px-4 py-3 pl-10 text-xs text-slate-200 placeholder-slate-500 outline-none transition"
                required
              />
              <Lock className="absolute left-3.5 top-3.5 text-teal-500/70" size={14} />
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full py-3 rounded-xl bg-gradient-to-r from-emerald-500 to-cyan-500 hover:from-emerald-400 hover:to-cyan-400 text-xs font-extrabold text-slate-950 transition-all shadow-lg shadow-emerald-500/20 flex items-center justify-center gap-1.5"
            >
              {loading ? (
                <span className="animate-spin rounded-full h-3.5 w-3.5 border-t-2 border-slate-950"></span>
              ) : (
                <span>Sign In with Email &amp; Password</span>
              )}
            </button>
          </form>
        )}

        {/* REGISTRATION STEP 1: Name, Email, Phone Number, Password */}
        {!isLogin && !otpStep && (
          <form onSubmit={handleRequestOtp} className="space-y-4">
            <div className="relative">
              <input
                type="text"
                value={name}
                onChange={e => setName(e.target.value)}
                placeholder="Full Name"
                className="w-full bg-slate-950/80 border border-teal-900/50 focus:border-emerald-400 rounded-xl px-4 py-3 pl-10 text-xs text-slate-200 placeholder-slate-500 outline-none transition"
                required
              />
              <User className="absolute left-3.5 top-3.5 text-teal-500/70" size={14} />
            </div>

            <div className="relative">
              <input
                type="email"
                value={email}
                onChange={e => setEmail(e.target.value)}
                placeholder="Email ID"
                className="w-full bg-slate-950/80 border border-teal-900/50 focus:border-emerald-400 rounded-xl px-4 py-3 pl-10 text-xs text-slate-200 placeholder-slate-500 outline-none transition"
                required
              />
              <Mail className="absolute left-3.5 top-3.5 text-teal-500/70" size={14} />
            </div>

            <div className="relative">
              <input
                type="tel"
                value={phoneNumber}
                onChange={e => setPhoneNumber(e.target.value)}
                placeholder="Phone Number (e.g. +91 9876543210)"
                className="w-full bg-slate-950/80 border border-teal-900/50 focus:border-emerald-400 rounded-xl px-4 py-3 pl-10 text-xs text-slate-200 placeholder-slate-500 outline-none transition"
                required
              />
              <Phone className="absolute left-3.5 top-3.5 text-teal-500/70" size={14} />
            </div>

            <div className="relative">
              <input
                type="password"
                value={password}
                onChange={e => setPassword(e.target.value)}
                placeholder="Create Password (min 6 characters)"
                minLength={6}
                className="w-full bg-slate-950/80 border border-teal-900/50 focus:border-emerald-400 rounded-xl px-4 py-3 pl-10 text-xs text-slate-200 placeholder-slate-500 outline-none transition"
                required
              />
              <Lock className="absolute left-3.5 top-3.5 text-teal-500/70" size={14} />
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full py-3 rounded-xl bg-gradient-to-r from-emerald-500 to-cyan-500 hover:from-emerald-400 hover:to-cyan-400 text-xs font-extrabold text-slate-950 transition-all shadow-lg shadow-emerald-500/20 flex items-center justify-center gap-1.5"
            >
              {loading ? (
                <span className="animate-spin rounded-full h-3.5 w-3.5 border-t-2 border-slate-950"></span>
              ) : (
                <span>Send Verification OTP to Email</span>
              )}
            </button>
          </form>
        )}

        {/* REGISTRATION STEP 2: Verify Email OTP -> Creates Account */}
        {!isLogin && otpStep && (
          <form onSubmit={handleVerifyOtp} className="space-y-4">
            <div className="p-3 rounded-xl bg-cyan-950/30 border border-cyan-500/30 text-xs text-cyan-200">
              {otpNotice}
            </div>

            {previewOtp && (
              <div className="p-3.5 rounded-xl bg-amber-950/30 border border-amber-400/40 text-center space-y-1">
                <p className="text-[10px] font-bold uppercase tracking-wider text-amber-300">
                  Verification Email Code (Preview)
                </p>
                <p className="text-2xl font-black tracking-[0.35em] text-amber-200">{previewOtp}</p>
              </div>
            )}

            <div className="relative">
              <input
                type="text"
                inputMode="numeric"
                maxLength={6}
                value={otpCode}
                onChange={e => setOtpCode(e.target.value)}
                placeholder="Enter 6-digit OTP"
                className="w-full bg-slate-950/80 border border-teal-900/50 focus:border-emerald-400 rounded-xl px-4 py-3 pl-10 text-sm tracking-[0.25em] font-bold text-slate-100 placeholder-slate-500 outline-none transition text-center"
                required
              />
              <KeyRound className="absolute left-3.5 top-3.5 text-emerald-400" size={16} />
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full py-3 rounded-xl bg-gradient-to-r from-emerald-500 to-cyan-500 hover:from-emerald-400 hover:to-cyan-400 text-xs font-extrabold text-slate-950 transition-all shadow-lg shadow-emerald-500/20 flex items-center justify-center gap-1.5"
            >
              {loading ? (
                <span className="animate-spin rounded-full h-3.5 w-3.5 border-t-2 border-slate-950"></span>
              ) : (
                <span>Verify OTP &amp; Create Account</span>
              )}
            </button>

            <div className="flex items-center justify-between text-xs pt-1">
              <button
                type="button"
                onClick={() => setOtpStep(false)}
                className="inline-flex items-center gap-1 text-slate-400 hover:text-slate-200"
              >
                <ArrowLeft size={12} /> Edit Details
              </button>
              <button
                type="button"
                onClick={handleRequestOtp}
                disabled={loading}
                className="text-cyan-400 font-bold hover:underline"
              >
                Resend OTP
              </button>
            </div>
          </form>
        )}

        {/* Divider */}
        {isLogin && (
          <>
            <div className="flex items-center justify-center gap-3 text-slate-700 text-[10px] uppercase font-bold tracking-widest">
              <div className="h-[1px] bg-slate-850 flex-1"></div>
              <span>Or Continue With</span>
              <div className="h-[1px] bg-slate-850 flex-1"></div>
            </div>

            <button
              type="button"
              onClick={handleGoogleMock}
              className="w-full flex items-center justify-center gap-2.5 py-3 rounded-xl bg-slate-900 hover:bg-slate-800 border border-slate-800 text-xs font-bold text-slate-300 transition"
            >
              <svg className="h-4 w-4" viewBox="0 0 24 24">
                <path fill="#EA4335" d="M12 5.04c1.78 0 3.39.61 4.65 1.8l3.47-3.47C17.97 1.25 15.18.5 12 .5 7.42.5 3.49 3.12 1.57 6.94l3.99 3.1c.94-2.82 3.57-5 6.44-5z"/>
                <path fill="#4285F4" d="M23.5 12.25c0-.82-.07-1.61-.21-2.38H12v4.51h6.46c-.28 1.48-1.11 2.73-2.37 3.58l3.68 2.85c2.15-1.98 3.38-4.9 3.38-8.31z"/>
                <path fill="#FBBC05" d="M5.56 10.04a7.1 7.1 0 0 1 0-4.14L1.57 2.8a11.96 11.96 0 0 0 0 10.37l3.99-3.13z"/>
                <path fill="#34A853" d="M12 23.5c3.24 0 5.97-1.07 7.96-2.92l-3.68-2.85c-1.02.68-2.33 1.09-3.96 1.09-2.87 0-5.3-1.93-6.17-4.52L1.76 17.3c1.92 3.82 5.85 6.2 10.24 6.2z"/>
              </svg>
              <span>Continue with Google</span>
            </button>
          </>
        )}
      </div>
    </div>
  );
}
