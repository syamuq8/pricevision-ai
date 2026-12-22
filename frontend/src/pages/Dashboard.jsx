import React, { useState } from 'react';
import { Upload, Link as LinkIcon, Camera, Search, Sparkles } from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';
import PlatformCategorySelector from '../components/PlatformCategorySelector';
import { getRecommendedPlatformsForCategory } from '../utils/searchOptions';

export default function Dashboard({ onSearchComplete }) {
  const [loading, setLoading] = useState(false);
  const [loadingStep, setLoadingStep] = useState(0);
  const [urlInput, setUrlInput] = useState('');
  const [dragActive, setDragActive] = useState(false);
  const [error, setError] = useState('');
  const [textQuery, setTextQuery] = useState('');
  const [imageOverride, setImageOverride] = useState('');
  const [selectedCategory, setSelectedCategory] = useState('auto');
  const [selectedPlatforms, setSelectedPlatforms] = useState(() =>
    getRecommendedPlatformsForCategory('auto')
  );

  const loadingSteps = [
    "Initializing CLIP Vision & ML engine...",
    "Running CLIP ViT-B-32 ONNX image analysis...",
    "Extracting label text with RapidOCR ONNX...",
    "Predicting category & price with Scikit-Learn...",
    "Querying live e-commerce providers...",
    "Generating AI smart recommendation...",
    "Rendering comparison dashboard..."
  ];

  const runDirectQuery = async (searchText, categoryOverride = null) => {
    if (!searchText.trim()) return;
    if (selectedPlatforms.length === 0) {
      setError('Please select at least 1 platform to compare.');
      return;
    }

    const activeCat = categoryOverride || selectedCategory;
    setLoading(true);
    setLoadingStep(3);
    setError('');

    const timer = setInterval(() => {
      setLoadingStep(prev => {
        if (prev < loadingSteps.length - 1) return prev + 1;
        return prev;
      });
    }, 600);

    const token = localStorage.getItem('pv_token');
    const headers = { 'Content-Type': 'application/json' };
    if (token) headers['Authorization'] = `Bearer ${token}`;

    try {
      const res = await fetch('/api/products/search/text', {
        method: 'POST',
        headers,
        body: JSON.stringify({
          query: searchText,
          category: activeCat === 'auto' ? null : activeCat,
          platforms: selectedPlatforms,
        })
      });

      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || 'Search failed.');
      }

      const data = await res.json();
      clearInterval(timer);
      onSearchComplete(data);
    } catch (err) {
      clearInterval(timer);
      setError(err.message || 'An error occurred during text search.');
      setLoading(false);
    }
  };

  const handleTextSearch = async (e) => {
    if (e) e.preventDefault();
    await runDirectQuery(textQuery);
  };

  const runImageSearch = async (file) => {
    if (file.size > 4.2 * 1024 * 1024) {
      setError('Image exceeds the 4.2 MB upload limit. Please use a smaller image or type the product name.');
      return;
    }
    if (selectedPlatforms.length === 0) {
      setError('Please select at least 1 platform to compare.');
      return;
    }

    setLoading(true);
    setLoadingStep(0);
    setError('');

    // Animate loader text
    const timer = setInterval(() => {
      setLoadingStep(prev => {
        if (prev < loadingSteps.length - 1) return prev + 1;
        return prev;
      });
    }, 900);

    const formData = new FormData();
    formData.append('file', file);
    if (imageOverride.trim()) {
      formData.append('query', imageOverride.trim());
    }
    if (selectedCategory && selectedCategory !== 'auto') {
      formData.append('category', selectedCategory);
    }
    formData.append('platforms', JSON.stringify(selectedPlatforms));

    const token = localStorage.getItem('pv_token');
    const headers = {};
    if (token) headers['Authorization'] = `Bearer ${token}`;

    try {
      const res = await fetch('/api/products/search/image', {
        method: 'POST',
        headers,
        body: formData
      });

      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || 'Image search failed. Please try again.');
      }

      const data = await res.json();
      clearInterval(timer);
      onSearchComplete(data);
    } catch (err) {
      clearInterval(timer);
      setError(err.message || 'An error occurred during image search.');
      setLoading(false);
    }
  };

  const handleUrlSubmit = async (e) => {
    e.preventDefault();
    if (!urlInput.trim()) return;
    if (selectedPlatforms.length === 0) {
      setError('Please select at least 1 platform to compare.');
      return;
    }

    setLoading(true);
    setLoadingStep(4); // Start later for url search since it doesn't need OCR/Vision
    setError('');

    const timer = setInterval(() => {
      setLoadingStep(prev => {
        if (prev < loadingSteps.length - 1) return prev + 1;
        return prev;
      });
    }, 700);

    const token = localStorage.getItem('pv_token');
    const headers = { 'Content-Type': 'application/json' };
    if (token) headers['Authorization'] = `Bearer ${token}`;

    try {
      const res = await fetch('/api/products/search/url', {
        method: 'POST',
        headers,
        body: JSON.stringify({
          url: urlInput,
          category: selectedCategory === 'auto' ? null : selectedCategory,
          platforms: selectedPlatforms,
        })
      });

      if (!res.ok) {
        const errData = await res.json();
        throw new Error(errData.detail || 'Failed to parse URL.');
      }

      const data = await res.json();
      clearInterval(timer);
      onSearchComplete(data);
    } catch (err) {
      clearInterval(timer);
      setError(err.message || 'An error occurred during url search.');
      setLoading(false);
    }
  };

  const handleDrag = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") {
      setDragActive(true);
    } else if (e.type === "dragleave") {
      setDragActive(false);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      runImageSearch(e.dataTransfer.files[0]);
    }
  };

  const handleFileChange = (e) => {
    if (e.target.files && e.target.files[0]) {
      const selectedFile = e.target.files[0];
      e.target.value = '';
      runImageSearch(selectedFile);
    }
  };

  // Run demo search helper
  const runDemoSearch = async (titleKeyword) => {
    // We create a mock file with filename like "iphone.jpg" or "sony.jpg" to trigger correct AI mapping
    const mockFile = new File(["mock_data"], `${titleKeyword}.jpg`, { type: "image/jpeg" });
    runImageSearch(mockFile);
  };

  return (
    <div className="max-w-4xl mx-auto py-12 px-4 flex flex-col items-center justify-center min-h-[85vh]">
      <AnimatePresence mode="wait">
        {!loading ? (
          <motion.div 
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -20 }}
            className="w-full text-center space-y-10"
          >
            {/* Header Text */}
            <div className="space-y-4">
              <motion.div 
                initial={{ scale: 0.9 }}
                animate={{ scale: 1 }}
                className="inline-flex items-center gap-2 bg-emerald-500/10 border border-emerald-400/25 text-emerald-300 px-3.5 py-1.5 rounded-full text-xs font-semibold shadow-sm shadow-emerald-500/10"
              >
                <Sparkles size={14} className="text-cyan-400" />
                Powered by CLIP ViT-B-32, RapidOCR &amp; ML Models
              </motion.div>
              <h1 className="text-4xl md:text-5xl font-extrabold tracking-tight">
                Compare Prices Using <br />
                <span className="bg-gradient-to-r from-emerald-400 via-cyan-300 to-amber-300 bg-clip-text text-transparent">
                  Image Vision &amp; URLs
                </span>
              </h1>
              <p className="text-slate-400 max-w-xl mx-auto text-base">
                Upload a product photo, drop an image, or paste an e-commerce product link to find the lowest live price across multiple stores.
              </p>
            </div>

            {/* Interactive Category & Platform Selection Panel */}
            <PlatformCategorySelector
              selectedCategory={selectedCategory}
              onCategoryChange={(catId) => {
                setSelectedCategory(catId);
                setError('');
              }}
              selectedPlatforms={selectedPlatforms}
              onPlatformsChange={(list) => {
                setSelectedPlatforms(list);
                setError('');
              }}
            />

            {/* Direct Text Search Option */}
            <form onSubmit={handleTextSearch} className="max-w-2xl mx-auto w-full glass-panel rounded-2xl p-1.5 flex gap-2 shadow-xl shadow-black/30">
              <div className="flex-1 flex items-center gap-3 px-3">
                <Search className="text-teal-400/80 shrink-0" size={18} />
                <input 
                  type="text" 
                  value={textQuery}
                  onChange={e => setTextQuery(e.target.value)}
                  placeholder="Or search product name directly (e.g. iPhone 15 Pro, Sony Headphones)..."
                  className="w-full bg-transparent text-xs text-slate-100 outline-none placeholder-slate-500"
                />
              </div>
              <button 
                type="submit"
                className="px-5 py-2.5 bg-gradient-to-r from-emerald-500 to-cyan-500 hover:from-emerald-400 hover:to-cyan-400 rounded-xl text-xs font-extrabold text-slate-950 transition flex items-center gap-1.5 shrink-0 shadow-md shadow-emerald-500/20"
              >
                <span>Search</span>
              </button>
            </form>

            {error && (
              <div className="max-w-2xl mx-auto p-3.5 rounded-xl bg-rose-950/30 border border-rose-500/40 text-xs text-rose-300 font-semibold">
                {error}
              </div>
            )}

            {/* Split Search Panel */}
            <div className="grid md:grid-cols-2 gap-6 text-left">
              {/* Image Drag & Drop Card */}
              <div 
                onDragEnter={handleDrag} 
                onDragOver={handleDrag} 
                onDragLeave={handleDrag} 
                onDrop={handleDrop}
                className={`relative group rounded-3xl border p-8 flex flex-col justify-between items-center text-center cursor-pointer transition-all duration-300 min-h-[320px] glass-card ${
                  dragActive 
                    ? 'border-emerald-400 bg-emerald-950/30 shadow-lg shadow-emerald-500/20' 
                    : 'border-teal-900/40 hover:border-cyan-400/50'
                }`}
              >
                <input 
                  type="file" 
                  id="image-upload" 
                  className="hidden" 
                  accept="image/*"
                  onChange={handleFileChange}
                />
                <label htmlFor="image-upload" className="w-full h-full flex flex-col justify-between items-center cursor-pointer">
                  <div className="p-5 rounded-2xl bg-teal-950/60 border border-teal-800/50 group-hover:scale-110 group-hover:bg-emerald-950/60 group-hover:border-emerald-400/40 transition-all duration-300">
                    <Camera size={32} className="text-teal-300 group-hover:text-emerald-300 transition" />
                  </div>
                  <div className="space-y-2 mt-4">
                    <h3 className="font-bold text-lg text-slate-100">Scan Product Image</h3>
                    <p className="text-sm text-slate-400 px-4">
                      Drag and drop your image here, or <span className="text-emerald-400 font-semibold group-hover:underline">browse files</span>
                    </p>
                  </div>
                  
                  {/* Optional Override Query */}
                  <div className="w-full mt-4" onClick={(e) => { e.preventDefault(); e.stopPropagation(); }}>
                    <input 
                      type="text" 
                      value={imageOverride}
                      onChange={e => setImageOverride(e.target.value)}
                      onKeyDown={e => {
                        if (e.key === 'Enter' && imageOverride.trim()) {
                          e.preventDefault();
                          runDirectQuery(imageOverride);
                        }
                      }}
                      placeholder="Optional: Type product name override..."
                      className="w-full bg-slate-950/80 border border-teal-900/50 focus:border-emerald-400 rounded-xl px-4 py-2.5 text-xs outline-none text-slate-200 transition text-center placeholder-slate-500"
                    />
                  </div>

                  <span className="text-[10px] text-slate-500 font-medium tracking-wider uppercase mt-4">Supports JPG, PNG, WEBP</span>
                </label>
              </div>

              {/* URL Input Card */}
              <div className="rounded-3xl border border-teal-900/40 glass-card p-8 flex flex-col justify-between min-h-[300px]">
                <div className="flex flex-col items-center text-center">
                  <div className="p-5 rounded-2xl bg-teal-950/60 border border-teal-800/50">
                    <LinkIcon size={32} className="text-cyan-300" />
                  </div>
                  <h3 className="font-bold text-lg text-slate-100 mt-4">Paste Product Link</h3>
                  <p className="text-sm text-slate-400 mt-2 px-2">
                    Paste product links from Amazon, Flipkart, Myntra, Ajio, Meesho, Croma, JioMart, etc.
                  </p>
                </div>

                <form onSubmit={handleUrlSubmit} className="space-y-3 mt-6">
                  <div className="relative">
                    <input 
                      type="text" 
                      value={urlInput}
                      onChange={(e) => setUrlInput(e.target.value)}
                      placeholder="https://www.amazon.in/dp/..."
                      className="w-full bg-slate-950/80 border border-teal-900/50 focus:border-cyan-400 focus:ring-1 focus:ring-cyan-400 rounded-xl px-4 py-3.5 pr-12 text-sm text-slate-200 placeholder-slate-500 outline-none transition"
                    />
                    <button 
                      type="submit"
                      className="absolute right-2.5 top-2.5 p-2 rounded-lg bg-gradient-to-r from-emerald-500 to-cyan-500 hover:from-emerald-400 hover:to-cyan-400 text-slate-950 transition-all shadow-md shadow-emerald-500/20"
                    >
                      <Search size={16} />
                    </button>
                  </div>
                </form>
              </div>
            </div>

            {/* Quick Demo Search section */}
            <div className="space-y-4 pt-6">
              <h4 className="text-xs font-semibold text-teal-400/80 tracking-widest uppercase">Quick Demo Searches</h4>
              <div className="flex flex-wrap justify-center gap-3">
                {[
                  { name: "iPhone 15 Pro", keyword: "iphone", color: "from-emerald-400 to-teal-500" },
                  { name: "Sony WH-1000XM5", keyword: "sony", color: "from-cyan-400 to-sky-500" },
                  { name: "Adidas Running Shoes", keyword: "adidas", color: "from-teal-400 to-emerald-500" },
                  { name: "Nescafe Gold Coffee", keyword: "coffee", color: "from-amber-400 to-orange-500" }
                ].map(demo => (
                  <button
                    key={demo.name}
                    onClick={() => runDemoSearch(demo.keyword)}
                    className="flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-bold glass-card hover:border-emerald-400/50 transition-all text-slate-200 shadow-sm"
                  >
                    <div className={`h-2.5 w-2.5 rounded-full bg-gradient-to-tr ${demo.color}`} />
                    {demo.name}
                  </button>
                ))}
                <button
                  onClick={() => {
                    setSelectedCategory('Electronics - Mobile Accessories');
                    runDirectQuery('Apple 20W USB-C Fast Charger', 'Electronics - Mobile Accessories');
                  }}
                  className="flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-bold glass-card hover:border-emerald-400/50 transition-all text-slate-200 shadow-sm"
                >
                  <div className="h-2.5 w-2.5 rounded-full bg-gradient-to-tr from-emerald-300 to-cyan-400" />
                  20W Charger (Mobile Accessory)
                </button>
              </div>
            </div>
          </motion.div>
        ) : (
          /* Premium Vision scanning animation */
          <motion.div 
            initial={{ opacity: 0, scale: 0.95 }}
            animate={{ opacity: 1, scale: 1 }}
            exit={{ opacity: 0, scale: 1.05 }}
            className="flex flex-col items-center justify-center space-y-8 py-10"
          >
            {/* Spinning scanner orb */}
            <div className="relative h-28 w-28 flex items-center justify-center">
              <motion.div 
                animate={{ rotate: 360 }}
                transition={{ repeat: Infinity, duration: 4, ease: 'linear' }}
                className="absolute inset-0 rounded-full border-2 border-dashed border-cyan-400/40"
              />
              <motion.div 
                animate={{ scale: [1, 1.1, 1] }}
                transition={{ repeat: Infinity, duration: 2, ease: 'easeInOut' }}
                className="h-20 w-20 rounded-full bg-gradient-to-tr from-emerald-500 to-cyan-400 flex items-center justify-center shadow-2xl shadow-emerald-500/40 relative z-10"
              >
                <Upload className="text-slate-950 h-8 w-8 animate-pulse" />
              </motion.div>
              <div className="absolute inset-0 rounded-full bg-emerald-400/15 blur-xl animate-pulse" />
            </div>

            {/* Step text animation */}
            <div className="text-center space-y-2 max-w-sm">
              <h3 className="text-lg font-bold text-slate-100">Analyzing Product</h3>
              <div className="h-6 overflow-hidden relative">
                <AnimatePresence mode="popLayout">
                  <motion.p
                    key={loadingStep}
                    initial={{ y: 20, opacity: 0 }}
                    animate={{ y: 0, opacity: 1 }}
                    exit={{ y: -20, opacity: 0 }}
                    transition={{ duration: 0.3 }}
                    className="text-xs text-cyan-300 font-semibold"
                  >
                    {loadingSteps[loadingStep]}
                  </motion.p>
                </AnimatePresence>
              </div>
              <div className="w-48 h-1 bg-slate-800 rounded-full overflow-hidden mx-auto mt-4">
                <motion.div 
                  initial={{ width: 0 }}
                  animate={{ width: `${((loadingStep + 1) / loadingSteps.length) * 100}%` }}
                  transition={{ duration: 0.5 }}
                  className="h-full bg-gradient-to-r from-emerald-400 to-cyan-400"
                />
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
