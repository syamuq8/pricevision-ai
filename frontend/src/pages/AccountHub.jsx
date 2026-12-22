import React, { useContext, useEffect, useState } from 'react';
import { AuthContext } from '../context/AuthContext';
import {
  User, Mail, Phone, ShieldCheck, Eye, History as HistoryIcon,
  ShoppingBag, Heart, ExternalLink, RefreshCw, Trash2, Plus, Search, PackageCheck
} from 'lucide-react';

export default function AccountHub({ onReRunSearch, onStartSearch }) {
  const { user, token, logout } = useContext(AuthContext);
  const [dashboard, setDashboard] = useState(null);
  const [loading, setLoading] = useState(true);
  const [accountError, setAccountError] = useState('');
  const [subTab, setSubTab] = useState('all'); // 'all' | 'visited' | 'history' | 'orders'
  const [busyId, setBusyId] = useState('');

  // Quick Order Logger form state
  const [showOrderForm, setShowOrderForm] = useState(false);
  const [orderTitle, setOrderTitle] = useState('');
  const [orderStore, setOrderStore] = useState('Amazon');
  const [orderPrice, setOrderPrice] = useState('');
  const [orderUrl, setOrderUrl] = useState('');

  const fetchAccountData = async () => {
    if (!token) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setAccountError('');
    try {
      const res = await fetch('/api/account/dashboard', {
        headers: { 'Authorization': `Bearer ${token}` },
      });
      if (res.status === 401) {
        logout();
        setLoading(false);
        return;
      }
      if (!res.ok) {
        setAccountError('Could not load account dashboard right now.');
        setLoading(false);
        return;
      }
      const data = await res.json();
      setDashboard({
        ...data,
        visited: Array.isArray(data.visited) ? data.visited : [],
        history: Array.isArray(data.history) ? data.history : [],
        orders: Array.isArray(data.orders) ? data.orders : [],
        wishlist: Array.isArray(data.wishlist) ? data.wishlist : [],
      });
    } catch (err) {
      console.error('Failed to load account dashboard:', err);
      setAccountError('Network error loading account information.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAccountData();
  }, [token]);

  const handleReRunHistory = async (record) => {
    setBusyId(record.id);
    const headers = { 'Content-Type': 'application/json' };
    if (token) headers['Authorization'] = `Bearer ${token}`;

    try {
      let res;
      if (record.query_type === 'url') {
        res = await fetch('/api/products/search/url', {
          method: 'POST',
          headers,
          body: JSON.stringify({ url: record.query_val }),
        });
      } else {
        res = await fetch('/api/products/search/text', {
          method: 'POST',
          headers,
          body: JSON.stringify({ query: record.query_val }),
        });
      }
      if (res.ok && onReRunSearch) {
        onReRunSearch(await res.json());
      }
    } catch (err) {
      console.error(err);
    } finally {
      setBusyId('');
    }
  };

  const removeVisited = async (visitId) => {
    try {
      const res = await fetch(`/api/account/visited/${visitId}`, {
        method: 'DELETE',
        headers: { 'Authorization': `Bearer ${token}` },
      });
      if (res.ok) {
        setDashboard(prev => ({
          ...prev,
          visited: prev.visited.filter(v => v.id !== visitId),
        }));
      }
    } catch (err) {
      console.error(err);
    }
  };

  const recordOrderFromVisit = async (visit) => {
    try {
      const res = await fetch('/api/account/orders', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`,
        },
        body: JSON.stringify({
          product_id: visit.product_id || '',
          title: visit.title,
          site_name: visit.site_name,
          price: Number(visit.price) || 999,
          url: visit.url,
          image_url: visit.image_url,
          quantity: 1,
          status: 'Order Placed',
        }),
      });
      if (res.ok) {
        const created = await res.json();
        setDashboard(prev => ({
          ...prev,
          orders: [created, ...(prev.orders || [])],
        }));
      }
    } catch (err) {
      console.error(err);
    }
  };

  const handleCreateOrder = async (e) => {
    e.preventDefault();
    if (!orderTitle.trim() || !orderPrice) return;
    try {
      const res = await fetch('/api/account/orders', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`,
        },
        body: JSON.stringify({
          title: orderTitle.trim(),
          site_name: orderStore,
          price: Number(orderPrice),
          url: orderUrl.trim(),
          quantity: 1,
          status: 'Order Placed',
        }),
      });
      if (res.ok) {
        const created = await res.json();
        setDashboard(prev => ({
          ...prev,
          orders: [created, ...(prev.orders || [])],
        }));
        setOrderTitle('');
        setOrderPrice('');
        setOrderUrl('');
        setShowOrderForm(false);
      }
    } catch (err) {
      console.error(err);
    }
  };

  const updateOrderStatus = async (orderId, newStatus) => {
    try {
      const res = await fetch(`/api/account/orders/${orderId}`, {
        method: 'PATCH',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`,
        },
        body: JSON.stringify({ status: newStatus }),
      });
      if (res.ok) {
        setDashboard(prev => ({
          ...prev,
          orders: prev.orders.map(o => (o.id === orderId ? { ...o, status: newStatus } : o)),
        }));
      }
    } catch (err) {
      console.error(err);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[55vh]">
        <div className="animate-spin rounded-full h-9 w-9 border-t-2 border-b-2 border-emerald-400"></div>
      </div>
    );
  }

  const profile = dashboard?.user || user || {};
  const visited = Array.isArray(dashboard?.visited) ? dashboard.visited : [];
  const history = Array.isArray(dashboard?.history) ? dashboard.history : [];
  const orders = Array.isArray(dashboard?.orders) ? dashboard.orders : [];
  const wishlist = Array.isArray(dashboard?.wishlist) ? dashboard.wishlist : [];

  return (
    <div className="max-w-6xl mx-auto py-8 px-4 space-y-8">
      {accountError && (
        <div className="p-3.5 rounded-xl bg-rose-950/30 border border-rose-500/40 text-xs text-rose-300 font-semibold">
          {accountError}
        </div>
      )}
      {/* User Profile Card */}
      <div className="glass-panel p-6 sm:p-8 rounded-3xl border border-teal-900/40 flex flex-col md:flex-row md:items-center justify-between gap-6">
        <div className="flex items-start sm:items-center gap-4">
          <div className="h-16 w-16 rounded-2xl bg-gradient-to-tr from-emerald-500 to-cyan-400 flex items-center justify-center text-slate-950 font-black text-2xl shadow-lg shadow-emerald-500/20 shrink-0">
            {(profile.full_name || profile.email || 'U')[0].toUpperCase()}
          </div>
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-2xl font-black text-slate-100">
                {profile.full_name || 'Member Account'}
              </h2>
              {profile.email_verified && (
                <span className="inline-flex items-center gap-1 text-[10px] font-extrabold px-2.5 py-0.5 rounded-full bg-emerald-500/15 border border-emerald-400/35 text-emerald-300">
                  <ShieldCheck size={12} /> Verified Email
                </span>
              )}
            </div>
            <div className="flex flex-wrap items-center gap-4 text-xs text-slate-400">
              <span className="inline-flex items-center gap-1.5">
                <Mail size={13} className="text-cyan-400" /> {profile.email}
              </span>
              {profile.phone_number && (
                <span className="inline-flex items-center gap-1.5">
                  <Phone size={13} className="text-emerald-400" /> {profile.phone_number}
                </span>
              )}
              {profile.created_at && (
                <span>Joined {new Date(profile.created_at).toLocaleDateString('en-IN')}</span>
              )}
            </div>
          </div>
        </div>

        <button
          type="button"
          onClick={onStartSearch}
          className="px-5 py-3 rounded-2xl bg-gradient-to-r from-emerald-500 to-cyan-500 hover:from-emerald-400 hover:to-cyan-400 text-xs font-extrabold text-slate-950 transition shadow-lg shadow-emerald-500/20 flex items-center justify-center gap-2 shrink-0"
        >
          <Search size={15} />
          <span>New AI Price Search</span>
        </button>
      </div>

      {/* Activity Summary Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        {[
          { id: 'visited', label: 'Visited List', count: visited.length, icon: Eye, color: 'text-cyan-400' },
          { id: 'history', label: 'Search History', count: history.length, icon: HistoryIcon, color: 'text-emerald-400' },
          { id: 'orders', label: 'My Orders', count: orders.length, icon: ShoppingBag, color: 'text-amber-400' },
          { id: 'all', label: 'Wishlist Saved', count: wishlist.length, icon: Heart, color: 'text-rose-400' },
        ].map(stat => {
          const Icon = stat.icon;
          return (
            <button
              key={stat.label}
              type="button"
              onClick={() => setSubTab(stat.id)}
              className="glass-card p-5 rounded-2xl text-left space-y-2 hover:border-cyan-400/50 transition"
            >
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-bold uppercase tracking-wider text-slate-400">{stat.label}</span>
                <Icon size={16} className={stat.color} />
              </div>
              <p className="text-2xl font-black text-slate-100">{stat.count}</p>
            </button>
          );
        })}
      </div>

      {/* Sub-navigation Tabs */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-teal-900/40 pb-3">
        <div className="flex flex-wrap gap-2">
          {[
            { id: 'all', label: 'All Information' },
            { id: 'visited', label: `Visited List (${visited.length})` },
            { id: 'history', label: `Search History (${history.length})` },
            { id: 'orders', label: `Orders (${orders.length})` },
          ].map(tab => (
            <button
              key={tab.id}
              type="button"
              onClick={() => setSubTab(tab.id)}
              className={`px-3.5 py-1.5 rounded-xl text-xs font-bold transition ${
                subTab === tab.id
                  ? 'bg-gradient-to-r from-emerald-500 to-cyan-500 text-slate-950 shadow'
                  : 'bg-slate-900/70 border border-teal-900/40 text-slate-300 hover:text-cyan-300'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        <button
          type="button"
          onClick={() => setShowOrderForm(prev => !prev)}
          className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-emerald-950/50 hover:bg-emerald-900/50 border border-emerald-500/35 text-xs font-bold text-emerald-300 transition"
        >
          <Plus size={14} /> Add / Track Order
        </button>
      </div>

      {/* Quick Manual Order Entry Drawer */}
      {showOrderForm && (
        <form onSubmit={handleCreateOrder} className="glass-panel p-5 rounded-2xl border border-emerald-500/30 grid sm:grid-cols-4 gap-3 items-end">
          <div>
            <label className="text-[10px] font-bold uppercase text-slate-400 block mb-1">Product Title</label>
            <input
              type="text"
              value={orderTitle}
              onChange={e => setOrderTitle(e.target.value)}
              placeholder="e.g. Sony WH-1000XM5"
              className="w-full bg-slate-950/80 border border-teal-900/50 rounded-xl px-3 py-2 text-xs text-slate-100 outline-none focus:border-emerald-400"
              required
            />
          </div>
          <div>
            <label className="text-[10px] font-bold uppercase text-slate-400 block mb-1">Platform</label>
            <select
              value={orderStore}
              onChange={e => setOrderStore(e.target.value)}
              className="w-full bg-slate-950/80 border border-teal-900/50 rounded-xl px-3 py-2 text-xs text-slate-100 outline-none focus:border-emerald-400"
            >
              {['Amazon', 'Flipkart', 'Tata Cliq', 'Vijay Sales', 'Croma', 'Reliance Digital', 'Myntra', 'Ajio', 'Snapdeal', 'Meesho', 'Nykaa', 'FirstCry', 'JioMart'].map(s => (
                <option key={s} value={s}>{s}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="text-[10px] font-bold uppercase text-slate-400 block mb-1">Price Paid (₹)</label>
            <input
              type="number"
              min="1"
              value={orderPrice}
              onChange={e => setOrderPrice(e.target.value)}
              placeholder="e.g. 23599"
              className="w-full bg-slate-950/80 border border-teal-900/50 rounded-xl px-3 py-2 text-xs text-slate-100 outline-none focus:border-emerald-400"
              required
            />
          </div>
          <button
            type="submit"
            className="py-2 px-4 rounded-xl bg-gradient-to-r from-emerald-500 to-cyan-500 text-xs font-extrabold text-slate-950"
          >
            Save Order
          </button>
        </form>
      )}

      {/* SECTION 1: VISITED LIST */}
      {(subTab === 'all' || subTab === 'visited') && (
        <div className="space-y-4">
          <h3 className="text-lg font-extrabold text-slate-100 flex items-center gap-2">
            <Eye size={19} className="text-cyan-400" />
            Visited Products List ({visited.length})
          </h3>
          {visited.length === 0 ? (
            <div className="glass-card p-6 rounded-2xl text-xs text-slate-400 text-center">
              No visited product pages recorded yet. Click any store offer after searching to save it here automatically.
            </div>
          ) : (
            <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {visited.map(v => (
                <div key={v.id} className="glass-card p-4 rounded-2xl flex flex-col justify-between space-y-3">
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <span className="text-[10px] font-bold uppercase text-cyan-400">{v.site_name}</span>
                      <h4 className="font-bold text-xs text-slate-100 line-clamp-2 mt-0.5">{v.title}</h4>
                      {v.price && <p className="text-sm font-black text-emerald-300 mt-1">₹{Number(v.price).toLocaleString('en-IN')}</p>}
                    </div>
                    <button
                      type="button"
                      onClick={() => removeVisited(v.id)}
                      className="p-1.5 rounded-lg text-slate-500 hover:text-rose-400 transition"
                      title="Remove from visited"
                    >
                      <Trash2 size={13} />
                    </button>
                  </div>
                  <div className="flex items-center justify-between gap-2 pt-2 border-t border-teal-900/35 text-[10px]">
                    <span className="text-slate-500">{new Date(v.visited_at).toLocaleDateString('en-IN')}</span>
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => recordOrderFromVisit(v)}
                        className="px-2 py-1 rounded-lg bg-amber-500/15 border border-amber-400/30 text-amber-300 font-bold hover:bg-amber-500/25 transition"
                      >
                        + Ordered
                      </button>
                      <a
                        href={v.url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-gradient-to-r from-emerald-500 to-cyan-500 text-slate-950 font-extrabold"
                      >
                        Open <ExternalLink size={10} />
                      </a>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* SECTION 2: SEARCHING HISTORY */}
      {(subTab === 'all' || subTab === 'history') && (
        <div className="space-y-4">
          <h3 className="text-lg font-extrabold text-slate-100 flex items-center gap-2">
            <HistoryIcon size={19} className="text-emerald-400" />
            Search History ({history.length})
          </h3>
          {history.length === 0 ? (
            <div className="glass-card p-6 rounded-2xl text-xs text-slate-400 text-center">
              No searches recorded for your account yet. Search any product by photo, link, or name to see history here.
            </div>
          ) : (
            <div className="space-y-2.5">
              {history.map(rec => (
                <div key={rec.id} className="glass-card p-4 rounded-2xl flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div className="min-w-0">
                    <span className="text-[10px] font-extrabold uppercase text-emerald-400 tracking-wider">
                      {rec.query_type} Search
                    </span>
                    <h4 className="font-bold text-sm text-slate-100 truncate">{rec.query_val}</h4>
                    <p className="text-[10px] text-slate-400">
                      {new Date(rec.created_at).toLocaleString('en-IN')} • {rec.results?.length || 0} platform offers
                    </p>
                  </div>
                  <button
                    type="button"
                    disabled={busyId === rec.id}
                    onClick={() => handleReRunHistory(rec)}
                    className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-gradient-to-r from-emerald-500 to-cyan-500 text-xs font-extrabold text-slate-950 shrink-0 transition"
                  >
                    <RefreshCw size={12} className={busyId === rec.id ? 'animate-spin' : ''} />
                    <span>Compare Again</span>
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* SECTION 3: ORDERS */}
      {(subTab === 'all' || subTab === 'orders') && (
        <div className="space-y-4">
          <h3 className="text-lg font-extrabold text-slate-100 flex items-center gap-2">
            <PackageCheck size={19} className="text-amber-400" />
            My Orders ({orders.length})
          </h3>
          {orders.length === 0 ? (
            <div className="glass-card p-6 rounded-2xl text-xs text-slate-400 text-center">
              No orders tracked yet. Click &quot;+ Ordered&quot; on any visited/offer card or &quot;Add / Track Order&quot; above to save an order.
            </div>
          ) : (
            <div className="grid md:grid-cols-2 gap-4">
              {orders.map(order => (
                <div key={order.id} className="glass-card p-5 rounded-2xl space-y-3">
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="text-[10px] font-black text-cyan-300 bg-cyan-500/10 border border-cyan-400/25 px-2 py-0.5 rounded-full">
                          {order.order_number}
                        </span>
                        <span className="text-[10px] font-bold text-emerald-300">{order.site_name}</span>
                      </div>
                      <h4 className="font-bold text-sm text-slate-100 mt-1.5 line-clamp-2">{order.title}</h4>
                      <p className="text-base font-black text-slate-100 mt-1">
                        ₹{Number(order.price).toLocaleString('en-IN')}
                        <span className="text-[10px] text-slate-400 font-normal ml-2">Qty: {order.quantity || 1}</span>
                      </p>
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-teal-900/35 text-xs">
                    <select
                      value={order.status}
                      onChange={e => updateOrderStatus(order.id, e.target.value)}
                      className="bg-slate-950/80 border border-teal-900/50 rounded-lg px-2.5 py-1 text-[11px] font-bold text-amber-300 outline-none"
                    >
                      {['Order Placed', 'Confirmed', 'Shipped', 'Delivered', 'Cancelled'].map(st => (
                        <option key={st} value={st}>{st}</option>
                      ))}
                    </select>
                    <div className="flex items-center gap-3 text-[10px] text-slate-400">
                      <span>{new Date(order.ordered_at).toLocaleDateString('en-IN')}</span>
                      {order.url && (
                        <a
                          href={order.url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 text-cyan-300 font-bold hover:underline"
                        >
                          Store Page <ExternalLink size={10} />
                        </a>
                      )}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
