export const SEARCH_CATEGORIES = [
  {
    id: 'auto',
    label: 'Auto-Detect (AI)',
    short: 'Auto-Detect',
    icon: '✨',
    recommended: ['Amazon', 'Flipkart', 'Tata Cliq', 'Vijay Sales', 'Croma', 'Reliance Digital', 'Myntra', 'Snapdeal'],
  },
  {
    id: 'Electronics - Mobile Accessories',
    label: 'Mobile Accessories (Cases, Chargers, Power Banks)',
    short: 'Mobile Accessories',
    icon: '🔌',
    recommended: ['Amazon', 'Flipkart', 'Tata Cliq', 'Croma', 'Reliance Digital', 'Vijay Sales', 'Snapdeal', 'Meesho'],
  },
  {
    id: 'Electronics - Smartphones',
    label: 'Smartphones & 5G Mobiles',
    short: 'Smartphones',
    icon: '📱',
    recommended: ['Amazon', 'Flipkart', 'Tata Cliq', 'Vijay Sales', 'Croma', 'Reliance Digital', 'Snapdeal'],
  },
  {
    id: 'Electronics - Laptops',
    label: 'Laptops & Tablets',
    short: 'Laptops & Tablets',
    icon: '💻',
    recommended: ['Amazon', 'Flipkart', 'Tata Cliq', 'Vijay Sales', 'Croma', 'Reliance Digital', 'Snapdeal'],
  },
  {
    id: 'Electronics - Audio',
    label: 'Audio, Headphones & Speakers',
    short: 'Audio & Buds',
    icon: '🎧',
    recommended: ['Amazon', 'Flipkart', 'Tata Cliq', 'Vijay Sales', 'Croma', 'Reliance Digital', 'Myntra', 'Snapdeal'],
  },
  {
    id: 'Electronics - Wearables',
    label: 'Smartwatches & Wearables',
    short: 'Smartwatches',
    icon: '⌚',
    recommended: ['Amazon', 'Flipkart', 'Tata Cliq', 'Vijay Sales', 'Croma', 'Reliance Digital', 'Myntra', 'Snapdeal'],
  },
  {
    id: 'Electronics - Cameras & Gaming',
    label: 'Cameras & Gaming Consoles',
    short: 'Cameras & Gaming',
    icon: '🎮',
    recommended: ['Amazon', 'Flipkart', 'Tata Cliq', 'Vijay Sales', 'Croma', 'Reliance Digital', 'Myntra', 'Snapdeal'],
  },
  {
    id: 'Electronics - TV & Appliances',
    label: 'TVs & Large Appliances',
    short: 'TV & Appliances',
    icon: '📺',
    recommended: ['Amazon', 'Flipkart', 'Tata Cliq', 'Vijay Sales', 'Croma', 'Reliance Digital', 'Snapdeal'],
  },
  {
    id: 'Footwear',
    label: 'Footwear & Sneakers',
    short: 'Footwear',
    icon: '👟',
    recommended: ['Amazon', 'Flipkart', 'Myntra', 'Ajio', 'Tata Cliq', 'Snapdeal', 'Meesho'],
  },
  {
    id: 'Fashion',
    label: 'Fashion, Clothing & Bags',
    short: 'Fashion',
    icon: '👕',
    recommended: ['Amazon', 'Flipkart', 'Myntra', 'Ajio', 'Tata Cliq', 'Snapdeal', 'Meesho'],
  },
  {
    id: 'Beauty & Cosmetics',
    label: 'Beauty, Skincare & Perfumes',
    short: 'Beauty',
    icon: '💄',
    recommended: ['Nykaa', 'Myntra', 'Amazon', 'Flipkart', 'Tata Cliq'],
  },
  {
    id: 'Home & Kitchen',
    label: 'Home & Kitchen',
    short: 'Home & Kitchen',
    icon: '🏠',
    recommended: ['Amazon', 'Flipkart', 'Tata Cliq', 'Croma', 'Reliance Digital', 'Snapdeal'],
  },
  {
    id: 'Baby & Kids',
    label: 'Baby Care & Kids',
    short: 'Baby & Kids',
    icon: '🍼',
    recommended: ['FirstCry', 'Amazon', 'Flipkart', 'Snapdeal', 'Meesho'],
  },
  {
    id: 'Groceries',
    label: 'Groceries & Beverages',
    short: 'Groceries',
    icon: '🛒',
    recommended: ['Amazon', 'Flipkart', 'JioMart', 'Snapdeal'],
  },
];

export const ALL_PLATFORMS = [
  { site_name: 'Amazon', logo_color: '#FF9900' },
  { site_name: 'Flipkart', logo_color: '#2874F0' },
  { site_name: 'Tata Cliq', logo_color: '#10b981' },
  { site_name: 'Vijay Sales', logo_color: '#C8102E' },
  { site_name: 'Croma', logo_color: '#00E5D7' },
  { site_name: 'Reliance Digital', logo_color: '#E30A17' },
  { site_name: 'Myntra', logo_color: '#E6005C' },
  { site_name: 'Ajio', logo_color: '#64748b' },
  { site_name: 'Snapdeal', logo_color: '#E40046' },
  { site_name: 'Meesho', logo_color: '#F43397' },
  { site_name: 'Nykaa', logo_color: '#FC2779' },
  { site_name: 'FirstCry', logo_color: '#FF7C00' },
  { site_name: 'JioMart', logo_color: '#0C529C' },
];

export function getRecommendedPlatformsForCategory(categoryId) {
  const match = SEARCH_CATEGORIES.find((c) => c.id === categoryId);
  return match ? match.recommended : SEARCH_CATEGORIES[0].recommended;
}
