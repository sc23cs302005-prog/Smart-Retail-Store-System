import { motion } from "framer-motion";
import { Upload, Cpu, BarChart3 } from "lucide-react";

const steps = [
  { icon: Upload, title: "Upload Vendor Data", desc: "Provide transaction data from your vendor system in CSV or Excel format." },
  { icon: Cpu, title: "Intelligence Pipeline", desc: "The engine cleans data, tracks market prices, and scores suppliers automatically." },
  { icon: BarChart3, title: "Decision Outputs", desc: "Receive clear BUY/HOLD/DELAY guidance with trend-backed explanations." },
];

const HowItWorks = () => (
  <section id="how-it-works" className="py-24 bg-secondary/30">
    <div className="container mx-auto px-4">
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        whileInView={{ opacity: 1, y: 0 }}
        viewport={{ once: true }}
        className="text-center mb-16 space-y-4"
      >
        <h2 className="text-3xl sm:text-4xl font-bold">
          How It <span className="gradient-text">Works</span>
        </h2>
        <p className="text-muted-foreground max-w-xl mx-auto">Three simple steps to transform raw data into actionable intelligence.</p>
      </motion.div>

      <div className="grid md:grid-cols-3 gap-8 relative">
        {/* Connector line */}
        <div className="hidden md:block absolute top-16 left-[20%] right-[20%] h-0.5 bg-gradient-to-r from-primary to-accent" />

        {steps.map((s, i) => (
          <motion.div
            key={s.title}
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            transition={{ delay: i * 0.15 }}
            className="flex flex-col items-center text-center space-y-4 relative"
          >
            <div className="relative z-10 h-16 w-16 rounded-2xl gradient-primary flex items-center justify-center shadow-lg shadow-primary/20">
              <s.icon className="h-7 w-7 text-primary-foreground" />
            </div>
            <span className="text-xs font-bold text-primary">STEP {i + 1}</span>
            <h3 className="text-lg font-semibold">{s.title}</h3>
            <p className="text-sm text-muted-foreground max-w-xs">{s.desc}</p>
          </motion.div>
        ))}
      </div>
    </div>
  </section>
);

export default HowItWorks;
