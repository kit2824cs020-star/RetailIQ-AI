/** @type {import('next').NextConfig} */
const nextConfig = {
  output: "standalone", // small Docker image; Vercel ignores it
  reactStrictMode: true,
  poweredByHeader: false,
};
export default nextConfig;
