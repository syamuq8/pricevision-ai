import React from 'react';
import { Check, Layers, Store } from 'lucide-react';
import {
  ALL_PLATFORMS,
  SEARCH_CATEGORIES,
  getRecommendedPlatformsForCategory,
} from '../utils/searchOptions';

/**
 * Interactive Category and Multi-Platform selector shared across Dashboard and SearchResults.
 */
export default function PlatformCategorySelector({
  selectedCategory,
  onCategoryChange,
  selectedPlatforms,
  onPlatformsChange,
  compact = false,
}) {
  const handleSelectCategory = (catId) => {
    onCategoryChange(catId);
    onPlatformsChange(getRecommendedPlatformsForCategory(catId));
  };

  const togglePlatform = (siteName) => {
    if (selectedPlatforms.includes(siteName)) {
      onPlatformsChange(selectedPlatforms.filter((p) => p !== siteName));
    } else {
      onPlatformsChange([...selectedPlatforms, siteName]);
    }
  };

  const selectAll = () => onPlatformsChange(ALL_PLATFORMS.map((p) => p.site_name));
  const selectRecommended = () =>
    onPlatformsChange(getRecommendedPlatformsForCategory(selectedCategory));
  const clearAll = () => onPlatformsChange([]);

  return (
    <div
      className={`glass-panel rounded-3xl border border-teal-900/40 text-left space-y-4 ${
        compact ? 'p-4' : 'p-5 sm:p-6'
      }`}
    >
      {/* Category Selector */}
      <div className="space-y-2.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Layers size={15} className="text-emerald-400" />
            <span className="text-xs font-extrabold uppercase tracking-wider text-slate-200">
              1. Select Category
            </span>
          </div>
          <span className="text-[11px] font-semibold text-cyan-300">
            {SEARCH_CATEGORIES.find((c) => c.id === selectedCategory)?.label || selectedCategory}
          </span>
        </div>

        <div className="flex flex-wrap gap-2">
          {SEARCH_CATEGORIES.map((cat) => {
            const active = selectedCategory === cat.id;
            return (
              <button
                key={cat.id}
                type="button"
                onClick={() => handleSelectCategory(cat.id)}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold transition-all ${
                  active
                    ? 'bg-gradient-to-r from-emerald-500 to-cyan-500 text-slate-950 shadow-md shadow-emerald-500/20'
                    : 'bg-slate-950/60 hover:bg-teal-950/60 text-slate-300 border border-teal-900/40 hover:border-cyan-400/50'
                }`}
              >
                <span>{cat.icon}</span>
                <span>{cat.short}</span>
              </button>
            );
          })}
        </div>
      </div>

      <div className="h-[1px] bg-teal-900/35" />

      {/* Multi-Platform Selector */}
      <div className="space-y-2.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Store size={15} className="text-cyan-400" />
            <span className="text-xs font-extrabold uppercase tracking-wider text-slate-200">
              2. Select Platforms for Results
            </span>
            <span className="text-[10px] font-black px-2 py-0.5 rounded-full bg-emerald-500/15 border border-emerald-400/30 text-emerald-300">
              {selectedPlatforms.length} selected
            </span>
          </div>

          <div className="flex items-center gap-2 text-[11px] font-bold">
            <button
              type="button"
              onClick={selectRecommended}
              className="px-2.5 py-1 rounded-lg bg-slate-950/70 hover:bg-teal-950/70 border border-teal-900/40 text-cyan-300 transition"
            >
              Recommended
            </button>
            <button
              type="button"
              onClick={selectAll}
              className="px-2.5 py-1 rounded-lg bg-slate-950/70 hover:bg-teal-950/70 border border-teal-900/40 text-emerald-300 transition"
            >
              Select All ({ALL_PLATFORMS.length})
            </button>
            <button
              type="button"
              onClick={clearAll}
              className="px-2.5 py-1 rounded-lg bg-slate-950/70 hover:bg-rose-950/40 border border-teal-900/40 text-slate-400 hover:text-rose-300 transition"
            >
              Clear
            </button>
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          {ALL_PLATFORMS.map((plat) => {
            const isSelected = selectedPlatforms.includes(plat.site_name);
            return (
              <button
                key={plat.site_name}
                type="button"
                role="checkbox"
                aria-checked={isSelected}
                onClick={() => togglePlatform(plat.site_name)}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold transition-all border ${
                  isSelected
                    ? 'bg-emerald-950/50 border-emerald-400/60 text-emerald-200 shadow-sm shadow-emerald-500/15'
                    : 'bg-slate-950/50 border-teal-900/35 text-slate-400 hover:text-slate-200 hover:border-teal-700/60'
                }`}
              >
                <span
                  className="h-2 w-2 rounded-full shrink-0"
                  style={{ backgroundColor: plat.logo_color }}
                />
                <span>{plat.site_name}</span>
                {isSelected && <Check size={12} className="text-emerald-400 shrink-0" />}
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}
