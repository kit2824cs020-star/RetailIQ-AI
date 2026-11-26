// Image registry. To use real photos, replace these paths (or drop files with the same names in /public/assets).
export const bannerUrl = (cfg) => cfg?.banner_url || `/assets/banners/${cfg?.banner || "general"}.svg`;
export const categoryTile = (key) => `/assets/categories/${key}.svg`;
export const festivalImage = (name) => `/assets/festivals/${name}.svg`;
