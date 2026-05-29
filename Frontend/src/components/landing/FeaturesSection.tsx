import { motion } from "framer-motion";
import { Sparkles, TrendingUp, PackageX, BarChart2, Lightbulb, ShieldCheck } from "lucide-react";

const features = [
  { icon: ShieldCheck, title: "Auto Data Cleaning", desc: "Automatically detects and fixes errors, duplicates, and formatting issues in your data." },
  { icon: TrendingUp, title: "Margin & Cost Visibility", desc: "Track cost movement, selling performance, and margin health in real time." },
  { icon: PackageX, title: "Vendor Stock Risk Alerts", desc: "Detect stale or over-moving products and act before capital gets stuck." },
  { icon: BarChart2, title: "Market Price Trend Analysis", desc: "See commodity and product price direction to optimize purchase timing." },
  { icon: Lightbulb, title: "Supplier Recommendations", desc: "Get ranked supplier suggestions using price, rating, and historical outcomes." },
  { icon: Sparkles, title: "Decision-Ready Reports", desc: "Export PDF and CSV reports with recommendations and supporting metrics." },
];

const FeaturesSection = () => (
  <section id="features" className="py-24 relative">
    <div className="container mx-auto px-4">
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        whileInView={{ opacity: 1, y: 0 }}
        viewport={{ once: true }}
        className="text-center mb-16 space-y-4"
      >
        <h2 className="text-3xl sm:text-4xl font-bold">
          Everything You Need to <span className="gradient-text">Grow Smarter</span>
        </h2>
        <p className="text-muted-foreground max-w-2xl mx-auto">
          Purpose-built capabilities for vendor users who need confident purchase decisions without complexity.
        </p>
      </motion.div>

      <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-6">
        {features.map((f, i) => (
          <motion.div
            key={f.title}
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            transition={{ delay: i * 0.1 }}
            className="glass-card-hover rounded-2xl p-6 space-y-4"
          >
            <div className="h-12 w-12 rounded-xl gradient-primary flex items-center justify-center">
              <f.icon className="h-6 w-6 text-primary-foreground" />
            </div>
            <h3 className="text-lg font-semibold">{f.title}</h3>
            <p className="text-sm text-muted-foreground leading-relaxed">{f.desc}</p>
          </motion.div>
        ))}
      </div>
    </div>
  </section>
);

export default FeaturesSection;
