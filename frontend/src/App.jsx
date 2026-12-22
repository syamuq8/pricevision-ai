import React, { useState, useContext } from 'react';
import Sidebar from './components/Sidebar';
import ParticleBackground from './components/ParticleBackground';
import Dashboard from './pages/Dashboard';
import SearchResults from './pages/SearchResults';
import Wishlist from './pages/Wishlist';
import History from './pages/History';
import Admin from './pages/Admin';
import Auth from './pages/Auth';
import AccountHub from './pages/AccountHub';
import { AuthProvider, AuthContext } from './context/AuthContext';
import { ThemeProvider, ThemeContext } from './context/ThemeContext';

class AppErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, errorMessage: '' };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, errorMessage: error?.message || 'Unexpected render error' };
  }

  componentDidCatch(error, info) {
    console.error('UI ErrorBoundary caught:', error, info);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-screen flex items-center justify-center bg-[#03080b] text-slate-100 p-6">
          <div className="glass-panel max-w-md w-full p-8 rounded-3xl text-center space-y-4">
            <h2 className="text-xl font-black text-emerald-300">Recovered from View Error</h2>
            <p className="text-xs text-slate-400">{this.state.errorMessage}</p>
            <button
              type="button"
              onClick={() => {
                this.setState({ hasError: false, errorMessage: '' });
                if (this.props.onReset) this.props.onReset();
              }}
              className="px-5 py-2.5 rounded-xl bg-gradient-to-r from-emerald-500 to-cyan-500 text-xs font-extrabold text-slate-950"
            >
              Return to AI Search
            </button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}

function AppContent() {
  const { theme } = useContext(ThemeContext);
  const { user, loading: authLoading } = useContext(AuthContext);
  const [activeTab, setActiveTab] = useState('search');
  const [currentSearch, setCurrentSearch] = useState(null);

  const handleSearchComplete = (data) => {
    setCurrentSearch(data);
    setActiveTab('results');
  };

  const handleBackToSearch = () => {
    setCurrentSearch(null);
    setActiveTab('search');
  };

  const requiresAuth = ['account', 'wishlist', 'history', 'admin'].includes(activeTab);

  return (
    <div
      className={`theme-backdrop flex min-h-screen relative overflow-x-hidden transition-colors duration-300 ${
        theme === 'dark' ? 'text-slate-100' : 'text-slate-900'
      }`}
    >
      {/* Animated Aurora Ambient Glow Layers */}
      <div aria-hidden="true" className="fixed inset-0 z-0 pointer-events-none overflow-hidden">
        <div
          className={`aurora-orb-one absolute -top-36 -left-24 h-[460px] w-[460px] rounded-full blur-[120px] ${
            theme === 'dark' ? 'bg-emerald-500/20' : 'bg-emerald-400/25'
          }`}
        />
        <div
          className={`aurora-orb-two absolute top-1/4 -right-28 h-[520px] w-[520px] rounded-full blur-[130px] ${
            theme === 'dark' ? 'bg-cyan-500/20' : 'bg-sky-400/25'
          }`}
        />
        <div
          className={`aurora-orb-one absolute -bottom-40 left-1/3 h-[420px] w-[420px] rounded-full blur-[125px] ${
            theme === 'dark' ? 'bg-teal-500/15' : 'bg-teal-300/25'
          }`}
        />
      </div>

      {/* Interactive Moving Particle Constellation Canvas */}
      <ParticleBackground />

      {/* Sidebar Navigation */}
      <Sidebar activeTab={activeTab} setActiveTab={setActiveTab} />

      {/* Main Content Pane */}
      <main className="relative z-10 flex-1 lg:pl-64 min-h-screen overflow-x-hidden pt-16 lg:pt-0">
        <div className="min-h-screen py-6 px-4 sm:px-6 md:px-8">
          <AppErrorBoundary onReset={handleBackToSearch}>
            {activeTab === 'search' && (
              <Dashboard onSearchComplete={handleSearchComplete} />
            )}
            {activeTab === 'results' && (
              currentSearch ? (
                <SearchResults
                  searchData={currentSearch}
                  onBack={handleBackToSearch}
                  onUpdateSearch={setCurrentSearch}
                />
              ) : (
                <Dashboard onSearchComplete={handleSearchComplete} />
              )
            )}
            {requiresAuth && !user && !authLoading && (
              <Auth onAuthSuccess={() => setActiveTab('account')} />
            )}
            {activeTab === 'wishlist' && user && <Wishlist />}
            {activeTab === 'history' && user && (
              <History onReRunSearch={handleSearchComplete} />
            )}
            {activeTab === 'account' && user && (
              <AccountHub
                onReRunSearch={handleSearchComplete}
                onStartSearch={() => setActiveTab('search')}
              />
            )}
            {activeTab === 'admin' && user && <Admin />}
            {activeTab === 'auth' && (
              <Auth onAuthSuccess={() => setActiveTab('account')} />
            )}
          </AppErrorBoundary>
        </div>
      </main>
    </div>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <ThemeProvider>
        <AppContent />
      </ThemeProvider>
    </AuthProvider>
  );
}
