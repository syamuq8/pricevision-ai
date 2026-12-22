import React, { useState, useEffect, useContext } from 'react';
import { 
  ArrowLeft, Heart, ExternalLink, ShieldCheck, Zap, Award, Percent, 
  TrendingDown, ShoppingCart, Info, Star, Compass, BellRing, SlidersHorizontal
} from 'lucide-react';
import { AuthContext } from '../context/AuthContext';
import { ResponsiveContainer, AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, Legend } from 'recharts';
import { motion } from 'framer-motion';
import PlatformCategorySelector from '../components/PlatformCategorySelector';

export default function SearchResults({ searchData, onBack, onUpdateSearch }) {
  const { user, token } = useContext(AuthContext);
  const { product_details: product, results = [], additional_stores = [], recommendations } = searchData;
  
  const [sortedResults, setSortedResults] = useState(results);
  const [sortBy, setSortBy] = useState('price-low');
  const [priceHistory, setPriceHistory] = useState([]);
  const [similarProducts, setSimilarProducts] = useState([]);
  const displayTitle = product.product_name || product.title || 'Product';
  const [wishlistAdded, setWishlistAdded] = useState(false);
  const [wishlistLoading, setWishlistLoading] = useState(false);
  const [similarLoading, setSimilarLoading] = useState(true);
  const [alertSet, setAlertSet] = useState(false);

  // States for query & platform filtering
  const [editQuery, setEditQuery] = useState(displayTitle);
  const [selectedCategory, setSelectedCategory] = useState(product.category || 'auto');
  const [selectedPlatforms, setSelectedPlatforms] = useState(
    searchData.selected_platforms || results.map(r => r.site_name)
  );
  const [showFilters, setShowFilters] = useState(false);
  const [searching, setSearching] = useState(false);
  const [searchError, setSearchError] = useState('');
  const [orderFeedback, setOrderFeedback] = useState('');

  useEffect(() => {
    setEditQuery(product.product_name || product.title || '');
    setSelectedCategory(product.category || 'auto');
    if (searchData.selected_platforms?.length) {
      setSelectedPlatforms(searchData.selected_platforms);
    } else {
      setSelectedPlatforms(results.map(r => r.site_name));
    }
    setAlertSet(false);
  }, [product.product_name, product.title, product.category, searchData.selected_platforms, results]);

  const recordProductVisit = (offerItem) => {
    if (!token || !offerItem?.url) return;
    fetch('/api/account/visited', {
      method: 'POST',
      keepalive: true,
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`,
      },
      body: JSON.stringify({
        product_id: product.product_id || '',
        title: offerItem.title || displayTitle,
        site_name: offerItem.site_name || 'Store',
        url: offerItem.url,
        price: offerItem.price,
        category: product.category || '',
        image_url: product.image_url,
      }),
    }).catch(() => {});
  };

  const recordOfferOrder = async (e, offerItem) => {
    if (e) e.stopPropagation();
    if (!user || !token) {
      setOrderFeedback('Please sign in first to track purchases in My Orders.');
      setTimeout(() => setOrderFeedback(''), 3500);
      return;
    }
    try {
      const res = await fetch('/api/account/orders', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`,
        },
        body: JSON.stringify({
          product_id: product.product_id || '',
          title: offerItem.title || displayTitle,
          site_name: offerItem.site_name,
          price: Number(offerItem.price),
          url: offerItem.url,
          image_url: product.image_url,
          quantity: 1,
          status: 'Order Placed',
        }),
      });
      if (res.ok) {
        setOrderFeedback(`Order saved for ${offerItem.site_name}! View it anytime in My Account → Orders.`);
        setTimeout(() => setOrderFeedback(''), 4000);
      }
    } catch (err) {
      console.error(err);
    }
  };

  const liveOffer = results.find(r => r.is_live);
  const bestOffer = sortedResults[0] || results[0];
  const bestDirectUrl = liveOffer?.url || bestOffer?.url || '';
  const openProductPage = (url, offerItem = null) => {
    if (offerItem) recordProductVisit(offerItem);
    if (url) window.open(url, '_blank', 'noopener,noreferrer');
  };
  const findStoreUrl = (siteName) => results.find(r => r.site_name === siteName)?.url;

  const executeTextSearch = async (queryText) => {
    if (!queryText?.trim()) return;
    if (selectedPlatforms.length === 0) {
      setSearchError('Please select at least 1 platform to compare.');
      setShowFilters(true);
      return;
    }
    
    setSearching(true);
    setSearchError('');
    
    try {
      const headers = { 'Content-Type': 'application/json' };
      if (token) headers['Authorization'] = `Bearer ${token}`;
      
      const res = await fetch('/api/products/search/text', {
        method: 'POST',
        headers,
        body: JSON.stringify({
          query: queryText.trim(),
          category: selectedCategory === 'auto' ? null : selectedCategory,
          platforms: selectedPlatforms,
        })
      });
      
      if (!res.ok) throw new Error('Search update failed');
      
      const data = await res.json();
      if (onUpdateSearch) {
        onUpdateSearch(data);
      }
    } catch (err) {
      setSearchError(err.message || 'Error updating query results.');
    } finally {
      setSearching(false);
    }
  };

  const handleUpdateSearch = async (e) => {
    e.preventDefault();
    await executeTextSearch(editQuery);
  };

  const runSimilarSearch = async (title) => {
    setEditQuery(title);
    await executeTextSearch(title);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  // Sorting Handler
  useEffect(() => {
    let sorted = [...results];
    if (sortBy === 'price-low') {
      sorted.sort((a, b) => a.price - b.price);
    } else if (sortBy === 'price-high') {
      sorted.sort((a, b) => b.price - a.price);
    } else if (sortBy === 'rating') {
      sorted.sort((a, b) => b.rating - a.rating);
    } else if (sortBy === 'discount') {
      sorted.sort((a, b) => b.discount - a.discount);
    } else if (sortBy === 'delivery') {
      // Free or cheaper delivery first
      const getDeliveryVal = (item) => {
        if (item.delivery_charge === 'Free') return 0;
        const num = parseInt(item.delivery_charge.replace(/\D/g, ''));
        return isNaN(num) ? 99 : num;
      };
      sorted.sort((a, b) => getDeliveryVal(a) - getDeliveryVal(b));
    }
    setSortedResults(sorted);
  }, [sortBy, results]);

  // Fetch similar products & price history
  useEffect(() => {
    if (!product?.product_id) return;
    // 1. Fetch Similar
    fetch(`/api/products/${product.product_id}/similar?category=${encodeURIComponent(product.category || '')}`)
      .then(async res => (res.ok ? res.json() : []))
      .then(data => {
        setSimilarProducts(Array.isArray(data) ? data : []);
        setSimilarLoading(false);
      })
      .catch(() => {
        setSimilarProducts([]);
        setSimilarLoading(false);
      });

    // 2. Fetch Price History
    fetch(`/api/products/${product.product_id}/price-history`)
      .then(async res => (res.ok ? res.json() : []))
      .then(data => setPriceHistory(Array.isArray(data) ? data : []))
      .catch(err => {
        console.error("History fetch error:", err);
        setPriceHistory([]);
      });
      
    // 3. Check if already in Wishlist
    if (user && token) {
      fetch('/api/wishlist', {
        headers: { 'Authorization': `Bearer ${token}` }
      })
      .then(async res => (res.ok ? res.json() : []))
      .then(data => {
        const list = Array.isArray(data) ? data : [];
        const exists = list.some(item => item.product_id === product.product_id);
        setWishlistAdded(exists);
      })
      .catch(err => console.error(err));
    }
  }, [product?.product_id, token, user]);

  // Add to Wishlist
  const handleAddToWishlist = async () => {
    if (!user) {
      alert("Please sign in to save products to your wishlist.");
      return;
    }
    
    if (!results || results.length === 0) return;

    setWishlistLoading(true);
    // Find cheapest offer to use as default product details
    const cheapestOffer = sortedResults[0] || results[0];
    
    try {
      const res = await fetch('/api/wishlist', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify({
          product_id: product.product_id,
          title: displayTitle,
          price: cheapestOffer.price,
          original_price: cheapestOffer.original_price,
          discount: cheapestOffer.discount,
          rating: cheapestOffer.rating,
          image_url: product.image_url,
          url: cheapestOffer.url,
          site_name: cheapestOffer.site_name
        })
      });

      if (res.ok) {
        setWishlistAdded(true);
      }
    } catch (err) {
      console.error(err);
    } finally {
      setWishlistLoading(false);
    }
  };

  const randomImageSuffix = () => {
    return Math.floor(Math.random() * (1600000 - 1500000) + 1500000);
  };

  // Helper tags generator
  const getBadgeType = (item) => {
    const isCheapest = item.price === Math.min(...results.map(r => r.price));
    const isHighestRated = item.rating === Math.max(...results.map(r => r.rating));
    const isFastestDel = item.delivery_date.toLowerCase().includes("tomorrow");
    const isBestDeal = item.discount === Math.max(...results.map(r => r.discount));
    
    if (isCheapest) return { text: "🟢 Lowest Price", bg: "bg-emerald-500/10 border-emerald-500/20 text-emerald-400" };
    if (isHighestRated) return { text: "⭐ Highest Rated", bg: "bg-amber-500/10 border-amber-500/20 text-amber-400" };
    if (isFastestDel) return { text: "🚚 Fastest Delivery", bg: "bg-blue-500/10 border-blue-500/20 text-blue-400" };
    if (isBestDeal) return { text: "🔥 Best Deal", bg: "bg-rose-500/10 border-rose-500/20 text-rose-400" };
    return null;
  };

  return (
    <div className="max-w-6xl mx-auto py-8 px-4 space-y-10">
      {/* Top action bar */}
      <div className="flex items-center justify-between border-b border-slate-800 pb-5">
        <button 
          onClick={onBack}
          className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-slate-900 border border-slate-800 text-slate-300 hover:text-white transition"
        >
          <ArrowLeft size={16} />
          <span>New Search</span>
        </button>

        <div className="flex items-center gap-3">
          <button 
            onClick={handleAddToWishlist}
            disabled={wishlistAdded || wishlistLoading}
            className={`flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-bold border transition ${
              wishlistAdded 
                ? 'bg-emerald-950/20 border-emerald-800 text-emerald-400' 
                : 'bg-slate-900 border-slate-800 text-slate-300 hover:border-slate-700 hover:text-white'
            }`}
          >
            <Heart size={16} className={wishlistAdded ? "fill-emerald-400" : ""} />
            <span>{wishlistAdded ? "Added to Wishlist" : "Save to Favorites"}</span>
          </button>
        </div>
      </div>

      {/* Query Corrector / Manual Override & Category + Platform Filter */}
      <div className="space-y-3">
        <div className="glass-panel p-5 rounded-3xl border border-teal-900/40 flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="space-y-1">
            <h4 className="text-xs font-black text-slate-300 uppercase tracking-widest">Matched Product Details</h4>
            <p className="text-xs text-slate-400">Edit query, category, or platforms below and compare again.</p>
          </div>
          <div className="flex flex-col sm:flex-row gap-2 max-w-2xl w-full justify-end">
            <button
              type="button"
              onClick={() => setShowFilters(prev => !prev)}
              className={`px-3.5 py-2.5 rounded-xl border text-xs font-bold flex items-center justify-center gap-1.5 shrink-0 transition ${
                showFilters
                  ? 'bg-emerald-500/20 border-emerald-400/50 text-emerald-300'
                  : 'bg-slate-950/70 border-teal-900/50 text-cyan-300 hover:border-cyan-400/50'
              }`}
            >
              <SlidersHorizontal size={13} />
              <span>Category &amp; Platforms ({selectedPlatforms.length})</span>
            </button>
            <form onSubmit={handleUpdateSearch} className="flex gap-2 flex-1">
              <input 
                type="text" 
                value={editQuery}
                onChange={e => setEditQuery(e.target.value)}
                placeholder="e.g. Sony WH-1000XM5 Headphones..."
                className="flex-1 bg-slate-950/80 border border-teal-900/50 focus:border-emerald-400 rounded-xl px-4 py-2.5 text-xs outline-none text-slate-200 transition"
              />
              <button 
                type="submit" 
                disabled={searching}
                className="px-4 py-2.5 rounded-xl bg-gradient-to-r from-emerald-500 to-cyan-500 hover:from-emerald-400 hover:to-cyan-400 text-xs font-extrabold text-slate-950 transition flex items-center gap-1.5 shrink-0"
              >
                {searching ? (
                  <span className="animate-spin rounded-full h-3 w-3 border-t border-slate-950"></span>
                ) : "Compare Again"}
              </button>
            </form>
          </div>
        </div>

        {showFilters && (
          <PlatformCategorySelector
            compact
            selectedCategory={selectedCategory}
            onCategoryChange={(catId) => {
              setSelectedCategory(catId);
              setSearchError('');
            }}
            selectedPlatforms={selectedPlatforms}
            onPlatformsChange={(list) => {
              setSelectedPlatforms(list);
              setSearchError('');
            }}
          />
        )}
      </div>
      {searchError && (
        <p className="text-xs text-rose-400 font-semibold px-2">{searchError}</p>
      )}

      {/* Main product summary banner */}
      <div className="grid md:grid-cols-3 gap-8 items-center bg-slate-900/30 border border-slate-800 p-8 rounded-3xl">
        <a
          href={bestDirectUrl || '#'}
          target={bestDirectUrl ? '_blank' : undefined}
          rel={bestDirectUrl ? 'noreferrer' : undefined}
          onClick={(e) => { if (!bestDirectUrl) e.preventDefault(); }}
          title={bestDirectUrl ? `Open ${displayTitle} on ${sortedResults[0]?.site_name || 'store'}` : displayTitle}
          className="group relative aspect-video md:aspect-square w-full rounded-2xl overflow-hidden bg-slate-950/50 flex items-center justify-center border border-teal-900/40 hover:border-emerald-400/60 transition block"
        >
          <img 
            src={product.image_url || "https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=400&fit=crop"} 
            alt={displayTitle}
            className="object-cover w-full h-full group-hover:scale-105 transition duration-300"
          />
          <span className="absolute top-3 left-3 bg-gradient-to-r from-emerald-500 to-cyan-500 text-slate-950 text-[10px] font-black px-2.5 py-1 rounded-full shadow">
            AI Match: {Math.round((product.confidence_score || 0.85) * 100)}%
          </span>
          {bestDirectUrl && (
            <span className="absolute bottom-3 right-3 bg-slate-950/85 border border-cyan-400/40 text-cyan-200 text-[10px] font-bold px-2.5 py-1 rounded-lg flex items-center gap-1 shadow">
              Open Product <ExternalLink size={10} />
            </span>
          )}
        </a>
        <div className="md:col-span-2 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs font-bold text-cyan-400 tracking-wider uppercase">{product.category}</span>
            {bestDirectUrl && (
              <a
                href={bestDirectUrl}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5 text-xs font-bold text-emerald-300 hover:text-emerald-200 bg-emerald-500/10 border border-emerald-500/30 px-3 py-1 rounded-full transition"
              >
                Best Offer on {sortedResults[0]?.site_name} <ExternalLink size={12} />
              </a>
            )}
          </div>
          {bestDirectUrl ? (
            <a
              href={bestDirectUrl}
              target="_blank"
              rel="noreferrer"
              className="group inline-flex items-center gap-2 text-2xl md:text-3xl font-extrabold text-slate-100 hover:text-cyan-300 transition"
            >
              <span>{displayTitle}</span>
              <ExternalLink size={20} className="opacity-60 group-hover:opacity-100 shrink-0" />
            </a>
          ) : (
            <h2 className="text-2xl md:text-3xl font-extrabold text-slate-100">{displayTitle}</h2>
          )}
          {product.specifications && (
            <p className="text-xs text-slate-400">{product.specifications}</p>
          )}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 pt-2">
            <div>
              <p className="text-[10px] text-slate-500 font-bold uppercase">Brand</p>
              <p className="text-sm font-semibold text-slate-300">{product.brand}</p>
            </div>
            <div>
              <p className="text-[10px] text-slate-500 font-bold uppercase">Model</p>
              <p className="text-sm font-semibold text-slate-300">{product.model_number}</p>
            </div>
            <div>
              <p className="text-[10px] text-slate-500 font-bold uppercase">Color</p>
              <p className="text-sm font-semibold text-slate-300">{product.color}</p>
            </div>
            <div>
              <p className="text-[10px] text-slate-500 font-bold uppercase">Variant</p>
              <p className="text-sm font-semibold text-slate-300">{product.variant}</p>
            </div>
          </div>
          {product.ocr_text && (
            <div className="mt-4 p-3.5 rounded-xl bg-slate-950/50 border border-slate-800 text-[11px] font-mono text-slate-400">
              <span className="text-[10px] font-bold text-slate-500 block mb-1">OCR EXTRACTED LABEL TEXT:</span>
              {product.ocr_text}
            </div>
          )}
        </div>
      </div>

      {/* AI Recommendation Dashboard Cards */}
      {recommendations && (
        <div className="space-y-4">
          <h3 className="text-lg font-extrabold text-slate-200 flex items-center gap-2">
            <Award className="text-emerald-400" size={20} />
            PriceVision AI Smart Recommendation
          </h3>
          <div className="grid md:grid-cols-4 gap-4">
            <div
              onClick={() => openProductPage(findStoreUrl(recommendations?.best_value?.site_name))}
              className={`p-5 rounded-2xl bg-emerald-950/10 border border-emerald-900/20 space-y-2 ${findStoreUrl(recommendations?.best_value?.site_name) ? 'cursor-pointer hover:border-emerald-500/50 transition' : ''}`}
            >
              <span className="text-[10px] font-bold text-emerald-400 tracking-wider uppercase flex items-center gap-1">
                <TrendingDown size={12} /> Best Value
              </span>
              <p className="text-xl font-extrabold text-slate-100">₹{Number(recommendations?.best_value?.price || 0).toLocaleString('en-IN')}</p>
              <p className="text-xs text-slate-400">{recommendations?.best_value?.site_name}: {recommendations?.best_value?.reason}</p>
            </div>
            <div
              onClick={() => openProductPage(findStoreUrl(recommendations?.highest_rated?.site_name))}
              className={`p-5 rounded-2xl bg-amber-950/10 border border-amber-900/20 space-y-2 ${findStoreUrl(recommendations?.highest_rated?.site_name) ? 'cursor-pointer hover:border-amber-500/50 transition' : ''}`}
            >
              <span className="text-[10px] font-bold text-amber-400 tracking-wider uppercase flex items-center gap-1">
                <Star size={12} className="fill-amber-400" /> Highest Rated
              </span>
              <p className="text-xl font-extrabold text-slate-100">{recommendations?.highest_rated?.rating || '4.3'}★</p>
              <p className="text-xs text-slate-400">{recommendations?.highest_rated?.site_name} Offer: {recommendations?.highest_rated?.reason}</p>
            </div>
            <div
              onClick={() => openProductPage(findStoreUrl(recommendations?.fastest_delivery?.site_name))}
              className={`p-5 rounded-2xl bg-blue-950/10 border border-blue-900/20 space-y-2 ${findStoreUrl(recommendations?.fastest_delivery?.site_name) ? 'cursor-pointer hover:border-blue-500/50 transition' : ''}`}
            >
              <span className="text-[10px] font-bold text-blue-400 tracking-wider uppercase flex items-center gap-1">
                <Zap size={12} /> Fastest Delivery
              </span>
              <p className="text-xl font-extrabold text-slate-100">{recommendations?.fastest_delivery?.delivery_date || '2 Days'}</p>
              <p className="text-xs text-slate-400">Via {recommendations?.fastest_delivery?.site_name}: {recommendations?.fastest_delivery?.reason}</p>
            </div>
            <div className="p-5 rounded-2xl bg-cyan-950/20 border border-cyan-500/25 space-y-2 flex flex-col justify-between">
              <div>
                <span className="text-[10px] font-bold text-cyan-400 tracking-wider uppercase">AI Saving Tip</span>
                <p className="text-xs font-semibold text-slate-200 mt-1">{recommendations?.savings_recommendation || 'Compare offers below.'}</p>
              </div>
              {user && (
                <button 
                  onClick={() => setAlertSet(true)}
                  disabled={alertSet}
                  className="flex items-center justify-center gap-1.5 mt-2 w-full py-1.5 rounded-lg bg-cyan-900/30 hover:bg-cyan-950 border border-cyan-500/40 text-[10px] font-bold text-cyan-300 transition"
                >
                  <BellRing size={12} /> {alertSet ? "Price Drop Alert Active!" : "Set Price Alert"}
                </button>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Main Comparison Section: Filters & Product Cards Grid */}
      <div className="space-y-6">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-800 pb-3">
          <div className="flex items-center gap-3">
            <h3 className="text-lg font-extrabold text-slate-200">Offers & Stores Comparison</h3>
            <span className="text-[11px] font-bold px-2.5 py-0.5 rounded-full bg-emerald-500/15 border border-emerald-400/30 text-emerald-300">
              {sortedResults.length} Platforms
            </span>
          </div>
          
          {/* Sorter Pills */}
          <div className="flex flex-wrap gap-2">
            {[
              { id: 'price-low', label: 'Lowest Price' },
              { id: 'rating', label: 'Highest Rated' },
              { id: 'discount', label: 'Highest Discount' },
              { id: 'delivery', label: 'Cheapest Delivery' }
            ].map(pill => (
              <button
                key={pill.id}
                onClick={() => setSortBy(pill.id)}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition ${
                  sortBy === pill.id 
                    ? 'bg-gradient-to-r from-emerald-500 to-cyan-500 text-slate-950 font-bold shadow-sm shadow-emerald-500/20' 
                    : 'bg-slate-900/70 text-slate-400 hover:text-cyan-300 border border-teal-900/40'
                }`}
              >
                {pill.label}
              </button>
            ))}
          </div>
        </div>

        {/* Product Cards Grid */}
        <div className="grid sm:grid-cols-2 md:grid-cols-3 gap-5">
          {sortedResults.map((item, idx) => {
            const badge = getBadgeType(item);
            return (
              <motion.div 
                key={item.site_name}
                role="link"
                tabIndex={0}
                onClick={() => openProductPage(item.url, item)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    openProductPage(item.url, item);
                  }
                }}
                initial={{ opacity: 0, y: 15 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: idx * 0.05 }}
                className="glass-card rounded-2xl p-5 flex flex-col justify-between min-h-[290px] relative overflow-hidden cursor-pointer hover:border-cyan-400/60 transition"
              >
                {/* Highlight Tag */}
                {badge && (
                  <span className={`absolute top-3 right-3 text-[9px] font-extrabold px-2.5 py-1 rounded-full border ${badge.bg}`}>
                    {badge.text}
                  </span>
                )}

                {/* Card Top */}
                <div className="space-y-3.5">
                  <div className="flex items-center gap-2">
                    <div 
                      className="h-8 w-8 rounded-lg flex items-center justify-center text-xs font-black shadow"
                      style={{ backgroundColor: item.logo_color, color: '#fff' }}
                    >
                      {item.site_name[0]}
                    </div>
                    <div>
                      <h4 className="font-bold text-slate-200 text-sm">{item.site_name}</h4>
                      <span className={`inline-flex items-center gap-1 text-[10px] font-semibold ${item.is_live ? 'text-emerald-400' : 'text-amber-400/90'}`}>
                        <span className={`h-1.5 w-1.5 rounded-full ${item.is_live ? 'bg-emerald-400' : 'bg-amber-400'}`}></span>
                        {item.is_live ? 'Live Product Page' : 'Est. Rate • Check Store'}
                      </span>
                    </div>
                  </div>

                  <div>
                    <a
                      href={item.url}
                      target="_blank"
                      rel="noreferrer"
                      onClick={(e) => {
                        e.stopPropagation();
                        recordProductVisit(item);
                      }}
                      className="font-semibold text-slate-300 hover:text-cyan-300 text-xs line-clamp-2 transition"
                    >
                      {item.title}
                    </a>
                  </div>
                </div>

                {/* Card Center: Pricing Details */}
                  <div className="my-4 space-y-1.5">
                    <div className="flex items-baseline gap-2">
                      <span className="text-2xl font-black text-slate-100">₹{Number(item.price || 0).toLocaleString('en-IN')}</span>
                      {item.discount > 0 && (
                        <>
                          <span className="text-xs text-slate-500 line-through">₹{Number(item.original_price || item.price || 0).toLocaleString('en-IN')}</span>
                          <span className="text-[10px] font-extrabold text-emerald-400 bg-emerald-500/10 px-1.5 py-0.5 rounded">
                            {item.discount}% OFF
                          </span>
                        </>
                      )}
                    </div>
                    
                    <div className="flex items-center gap-3 text-[10px] text-slate-400">
                      <span className="flex items-center gap-0.5 text-amber-400 font-bold">
                        <Star size={10} className="fill-amber-400" /> {item.rating || '4.3'}
                      </span>
                      <span>({Number(item.reviews_count || 0).toLocaleString('en-IN')} reviews)</span>
                    </div>

                    <div className="text-[10px] text-slate-500 pt-1 space-y-0.5">
                      <p>Delivery: <span className="text-slate-300 font-medium">{item.delivery_charge || 'Free'}</span> ({item.delivery_date || '2-3 Days'})</p>
                      <p>Stock: <span className={(item.stock_status || 'In Stock').toLowerCase().includes("out") ? "text-rose-500" : "text-emerald-500"}>{item.stock_status || 'In Stock'}</span></p>
                    </div>
                  </div>

                {/* Card Footer: Action Buttons */}
                <div className="space-y-2 mt-2">
                  <div className="grid grid-cols-2 gap-2">
                    <a 
                      href={item.url} 
                      target="_blank" 
                      rel="noreferrer"
                      onClick={(e) => {
                        e.stopPropagation();
                        recordProductVisit(item);
                      }}
                      className="flex items-center justify-center gap-1 py-2 rounded-xl bg-slate-800 hover:bg-slate-700/80 text-[10px] font-bold text-slate-200 border border-slate-700/50 transition"
                    >
                      <span>{item.is_live ? 'Product Page' : 'Check Store'}</span>
                      <ExternalLink size={10} />
                    </a>
                    <a 
                      href={item.url} 
                      target="_blank" 
                      rel="noreferrer"
                      onClick={(e) => {
                        e.stopPropagation();
                        recordProductVisit(item);
                      }}
                      className="flex items-center justify-center gap-1 py-2 rounded-xl bg-gradient-to-r from-emerald-500 to-cyan-500 hover:from-emerald-400 hover:to-cyan-400 text-[10px] font-extrabold text-slate-950 transition shadow shadow-emerald-500/15"
                    >
                      <span>{item.is_live ? 'Buy Now' : 'Visit Site'}</span>
                      <ShoppingCart size={10} />
                    </a>
                  </div>
                  <button
                    type="button"
                    onClick={(e) => recordOfferOrder(e, item)}
                    className="w-full py-1.5 rounded-xl bg-slate-950/60 hover:bg-emerald-950/50 border border-teal-900/40 hover:border-emerald-400/50 text-[10px] font-bold text-emerald-300 transition"
                  >
                    + Save / Track Order
                  </button>
                </div>
              </motion.div>
            );
          })}
        </div>

        {orderFeedback && (
          <div className="p-3 rounded-2xl bg-emerald-950/40 border border-emerald-400/40 text-xs font-bold text-emerald-300 text-center">
            {orderFeedback}
          </div>
        )}

        {/* Direct Links to Additional Retailers Without Live API/Price Scraping */}
        {additional_stores.length > 0 && (
          <div className="p-4 rounded-2xl bg-slate-900/30 border border-slate-800/80 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="flex items-center gap-2 text-xs font-bold text-slate-400">
              <Info size={14} className="text-cyan-400 shrink-0" />
              <span>Also Check Directly On Retailers</span>
            </div>
            <div className="flex flex-wrap gap-2">
              {additional_stores.map((store) => (
                <a
                  key={store.site_name}
                  href={store.url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-900 hover:bg-slate-800 border border-teal-900/40 hover:border-cyan-400/50 text-xs font-semibold text-slate-200 transition"
                >
                  <span
                    className="h-2 w-2 rounded-full"
                    style={{ backgroundColor: store.logo_color || '#10b981' }}
                  />
                  <span>{store.site_name}</span>
                  <ExternalLink size={10} className="text-slate-400" />
                </a>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Comparison Table Section */}
      <div className="space-y-4">
        <h3 className="text-lg font-extrabold text-slate-200">Comparison Table</h3>
        <div className="overflow-x-auto rounded-2xl border border-slate-800/80 bg-slate-900/10">
          <table className="w-full text-left border-collapse text-sm">
            <thead>
              <tr className="bg-slate-900/60 border-b border-slate-800 text-slate-400 text-xs font-bold">
                <th className="p-4">Website</th>
                <th className="p-4">Price</th>
                <th className="p-4">Rating</th>
                <th className="p-4">Discount</th>
                <th className="p-4">Delivery</th>
                <th className="p-4 text-right">Action</th>
              </tr>
            </thead>
            <tbody>
              {sortedResults.map((item) => (
                <tr
                  key={item.site_name}
                  onClick={() => openProductPage(item.url, item)}
                  className="border-b border-slate-850 hover:bg-slate-900/30 transition-all cursor-pointer"
                >
                  <td className="p-4 font-bold text-slate-200 flex items-center gap-2">
                    <div 
                      className="h-5 w-5 rounded flex items-center justify-center text-[10px] font-black"
                      style={{ backgroundColor: item.logo_color, color: '#fff' }}
                    >
                      {item.site_name[0]}
                    </div>
                    {item.site_name}
                  </td>
                  <td className="p-4 font-black text-slate-100">₹{item.price.toLocaleString()}</td>
                  <td className="p-4">
                    <span className="inline-flex items-center gap-0.5 text-xs text-amber-400 font-bold bg-amber-500/5 px-2 py-0.5 rounded border border-amber-500/10">
                      ★ {item.rating}
                    </span>
                  </td>
                  <td className="p-4 font-bold text-emerald-400">{item.discount}% OFF</td>
                  <td className="p-4 text-xs text-slate-400">{item.delivery_charge} ({item.delivery_date})</td>
                  <td className="p-4 text-right">
                    <a 
                      href={item.url} 
                      target="_blank" 
                      rel="noreferrer"
                      onClick={(e) => {
                        e.stopPropagation();
                        recordProductVisit(item);
                      }}
                      className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-gradient-to-r from-emerald-500 to-cyan-500 hover:from-emerald-400 hover:to-cyan-400 text-xs font-extrabold text-slate-950 transition shadow shadow-emerald-500/15"
                    >
                      Buy Now
                    </a>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Interactive Price History Chart */}
      {priceHistory.length > 0 && (
        <div className="space-y-4">
          <h3 className="text-lg font-extrabold text-slate-200 flex items-center gap-2">
            <TrendingDown className="text-cyan-400" size={20} />
            Price History Chart (30 Days)
          </h3>
          <div className="p-6 bg-slate-900/30 border border-slate-800 rounded-3xl">
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={priceHistory} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
                  <defs>
                    {/* Add gradients for each major site */}
                    <linearGradient id="colorAmazon" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#FF9900" stopOpacity={0.25}/>
                      <stop offset="95%" stopColor="#FF9900" stopOpacity={0.01}/>
                    </linearGradient>
                    <linearGradient id="colorFlipkart" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#2874F0" stopOpacity={0.25}/>
                      <stop offset="95%" stopColor="#2874F0" stopOpacity={0.01}/>
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" opacity={0.4} />
                  <XAxis dataKey="date" stroke="#64748b" fontSize={11} tickLine={false} />
                  <YAxis 
                    stroke="#64748b" 
                    fontSize={11} 
                    tickLine={false} 
                    tickFormatter={(tick) => `₹${tick/1000}k`}
                  />
                  <Tooltip 
                    contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: '12px' }}
                    labelStyle={{ color: '#94a3b8', fontWeight: 'bold', fontSize: '12px' }}
                    itemStyle={{ fontSize: '12px' }}
                  />
                  <Legend verticalAlign="top" height={36} iconType="circle" />
                  {results.slice(0, 3).map((r, i) => (
                    <Area 
                      key={r.site_name}
                      type="monotone" 
                      dataKey={r.site_name} 
                      stroke={r.logo_color} 
                      fillOpacity={1} 
                      fill={`url(#color${r.site_name})`} 
                    />
                  ))}
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}

      {/* Similar Products Recommendation */}
      {!similarLoading && similarProducts.length > 0 && (
        <div className="space-y-4">
          <h3 className="text-lg font-extrabold text-slate-200 flex items-center gap-2">
            <Compass className="text-emerald-400" size={20} />
            Similar Product Recommendations
          </h3>
          <div className="grid sm:grid-cols-3 gap-5">
            {similarProducts.map(item => (
              <div 
                key={item.id}
                role="button"
                tabIndex={0}
                onClick={() => runSimilarSearch(item.title)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    runSimilarSearch(item.title);
                  }
                }}
                className="p-5 rounded-2xl glass-card hover:border-cyan-400/60 cursor-pointer flex flex-col justify-between min-h-[220px] transition group"
              >
                <div>
                  <span className="text-[9px] font-bold text-emerald-300 uppercase tracking-widest bg-emerald-500/10 px-2 py-0.5 rounded border border-emerald-400/25">
                    {Math.round(item.match_score * 100)}% AI Match
                  </span>
                  <h4 className="font-bold text-sm text-slate-200 group-hover:text-cyan-300 mt-3 line-clamp-2 transition">{item.title}</h4>
                  <p className="text-xs text-slate-400 font-semibold mt-1">₹{item.price.toLocaleString()}</p>
                </div>
                <div className="mt-4 pt-3 border-t border-teal-900/40 flex justify-between items-center text-[10px] text-slate-500">
                  <span>{item.brand} • {item.category}</span>
                  <span className="text-cyan-400 font-bold group-hover:underline">Compare Live →</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
