import { BarChart3 } from "lucide-react";

const Footer = () => (
  <footer className="border-t border-border py-12">
    <div className="container mx-auto px-4 flex flex-col sm:flex-row items-center justify-between gap-4">
      <div className="flex items-center gap-2 font-bold">
        <div className="h-7 w-7 rounded-lg gradient-primary flex items-center justify-center">
          <BarChart3 className="h-4 w-4 text-primary-foreground" />
        </div>
        <span className="gradient-text">AI Vendor</span>
      </div>
      <p className="text-sm text-muted-foreground">
        © {new Date().getFullYear()} AI Vendor. Decision intelligence for vendor users.
      </p>
    </div>
  </footer>
);

export default Footer;
