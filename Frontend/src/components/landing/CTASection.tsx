import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { ArrowRight } from "lucide-react";
import { motion } from "framer-motion";

const CTASection = () => (
  <section className="py-24">
    <div className="container mx-auto px-4">
      <motion.div
        initial={{ opacity: 0, scale: 0.95 }}
        whileInView={{ opacity: 1, scale: 1 }}
        viewport={{ once: true }}
        className="relative rounded-3xl gradient-primary p-12 sm:p-16 text-center overflow-hidden"
      >
        <div className="absolute top-0 right-0 w-64 h-64 bg-accent/30 rounded-full blur-3xl" />
        <div className="absolute bottom-0 left-0 w-48 h-48 bg-primary-foreground/10 rounded-full blur-3xl" />

        <div className="relative z-10 space-y-6">
          <h2 className="text-3xl sm:text-4xl font-bold text-primary-foreground">
            Start optimizing vendor decisions today
          </h2>
          <p className="text-primary-foreground/80 max-w-lg mx-auto">
            Use AI Vendor to decide what to buy, when to buy, and which supplier offers the best value.
          </p>
          <Link to="/dashboard">
            <Button size="lg" className="bg-background text-foreground hover:bg-background/90 rounded-2xl font-semibold">
              Get Started
              <ArrowRight className="h-5 w-5" />
            </Button>
          </Link>
        </div>
      </motion.div>
    </div>
  </section>
);

export default CTASection;
