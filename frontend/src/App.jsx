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
import { AuthProvider } from './context/AuthContext';
import { ThemeProvider, ThemeContext } from './context/ThemeContext';

function AppContent() {
  const { theme } = useContext(ThemeContext);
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
          {activeTab === 'search' && (
            <Dashboard onSearchComplete={handleSearchComplete} />
          )}
          {activeTab === 'results' && currentSearch && (
            <SearchResults
              searchData={currentSearch}
              onBack={handleBackToSearch}
              onUpdateSearch={setCurrentSearch}
            />
          )}
          {activeTab === 'wishlist' && <Wishlist />}
          {activeTab === 'history' && (
            <History onReRunSearch={handleSearchComplete} />
          )}
          {activeTab === 'account' && (
            <AccountHub
              onReRunSearch={handleSearchComplete}
              onStartSearch={() => setActiveTab('search')}
            />
          )}
          {activeTab === 'admin' && <Admin />}
          {activeTab === 'auth' && (
            <Auth onAuthSuccess={() => setActiveTab('account')} />
          )}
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
