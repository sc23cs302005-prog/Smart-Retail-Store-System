import { FormEvent, useState } from "react";
import {
  Brain,
  Loader2,
  AlertTriangle,
  Sparkles,
  ShoppingCart,
  TrendingUp,
  Building2,
} from "lucide-react";
import { motion } from "framer-motion";
import { Button } from "@/components/ui/button";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

type DecisionResponse = {
  purchase_id: number;
  action: "BUY" | "HOLD" | "DELAY";
  decision: string;
  reason: string;
  confidence: number;
  insights: string;
  data_used: string[];
};

type PriceTrendResponse = {
  trend: "UP" | "DOWN" | "FLAT";
  change_percent: number;
  current_price: number;
  average_price: number;
};

type SupplierOption = {
  supplier_name: string;
  rating: number;
  unit_price: number;
  currency: string;
};

type SupplierResponse = {
  best_supplier: SupplierOption | null;
};

const InsightsPage = () => {
  const [productId, setProductId] = useState("Rice");
  const [quantity, setQuantity] = useState(20);
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [decision, setDecision] = useState<DecisionResponse | null>(null);
  const [trend, setTrend] = useState<PriceTrendResponse | null>(null);
  const [supplier, setSupplier] = useState<SupplierResponse | null>(null);

  const runDecisionFlow = async (event: FormEvent) => {
    event.preventDefault();
    const normalizedProduct = productId.trim();
    if (!normalizedProduct) {
      setErrorMessage("Please enter a product name.");
      return;
    }

    setLoading(true);
    setErrorMessage(null);

    try {
      const payload = {
        product_id: normalizedProduct,
        quantity,
      };

      const [decisionResponse, trendResponse, supplierResponse] = await Promise.all([
        fetch(`${API_BASE_URL}/purchase-decision`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        }),
        fetch(`${API_BASE_URL}/price-trend/${encodeURIComponent(normalizedProduct)}`),
        fetch(`${API_BASE_URL}/best-supplier/${encodeURIComponent(normalizedProduct)}`),
      ]);

      const decisionData = await decisionResponse.json();
      if (!decisionResponse.ok) {
        const detail = typeof decisionData?.detail === "string" ? decisionData.detail : "Decision request failed.";
        throw new Error(detail);
      }

      setDecision(decisionData as DecisionResponse);

      if (trendResponse.ok) {
        setTrend((await trendResponse.json()) as PriceTrendResponse);
      } else {
        setTrend(null);
      }

      if (supplierResponse.ok) {
        setSupplier((await supplierResponse.json()) as SupplierResponse);
      } else {
        setSupplier(null);
      }
    } catch (error) {
      const message = error instanceof Error ? error.message : "Decision request failed.";
      setErrorMessage(message);
      setDecision(null);
      setTrend(null);
      setSupplier(null);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6 max-w-5xl mx-auto">
      <div>
        <h1 className="text-2xl font-bold">Decision Assistant</h1>
        <p className="text-muted-foreground text-sm">Structured AI outputs for what to buy, when to buy, and which supplier to choose.</p>
      </div>

      <motion.form
        onSubmit={runDecisionFlow}
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        className="glass-card rounded-2xl p-6 grid md:grid-cols-3 gap-4"
      >
        <label className="space-y-2">
          <span className="text-sm font-medium">Product ID</span>
          <input
            value={productId}
            onChange={(event) => setProductId(event.target.value)}
            className="w-full rounded-xl border border-border bg-background px-3 py-2 text-sm"
            placeholder="e.g. Rice"
          />
        </label>

        <label className="space-y-2">
          <span className="text-sm font-medium">Quantity</span>
          <input
            type="number"
            min={1}
            value={quantity}
            onChange={(event) => setQuantity(Number(event.target.value))}
            className="w-full rounded-xl border border-border bg-background px-3 py-2 text-sm"
          />
        </label>

        <div className="flex items-end">
          <Button type="submit" variant="gradient" className="w-full" disabled={loading}>
            {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Brain className="h-4 w-4" />}
            Generate Decision
          </Button>
        </div>
      </motion.form>

      {errorMessage ? (
        <div className="rounded-xl border border-destructive/40 bg-destructive/10 p-4 text-sm text-destructive flex items-start gap-2">
          <AlertTriangle className="h-4 w-4 mt-0.5" />
          <span>{errorMessage}</span>
        </div>
      ) : null}

      {decision ? (
        <motion.div
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          className="glass-card rounded-2xl p-6 space-y-5"
        >
          <h3 className="font-semibold flex items-center gap-2">
            <Sparkles className="h-5 w-5 text-primary" />
            Structured AI Response
          </h3>

          <div className="grid md:grid-cols-3 gap-3 text-sm">
            <div className="rounded-xl bg-secondary/40 p-4">
              <p className="text-muted-foreground">Decision</p>
              <p className="font-semibold mt-1">{decision.decision}</p>
            </div>
            <div className="rounded-xl bg-secondary/40 p-4">
              <p className="text-muted-foreground">Action</p>
              <p className="font-semibold mt-1">{decision.action}</p>
            </div>
            <div className="rounded-xl bg-secondary/40 p-4">
              <p className="text-muted-foreground">Confidence</p>
              <p className="font-semibold mt-1">{(decision.confidence * 100).toFixed(0)}%</p>
            </div>
          </div>

          <div className="space-y-2">
            <p className="text-sm font-medium">Insights</p>
            <p className="text-sm text-muted-foreground leading-relaxed">{decision.insights}</p>
          </div>

          <div className="space-y-2">
            <p className="text-sm font-medium">Reason</p>
            <p className="text-sm text-muted-foreground leading-relaxed">{decision.reason}</p>
          </div>

          <div className="space-y-2">
            <p className="text-sm font-medium">Data Used</p>
            <div className="flex flex-wrap gap-2">
              {decision.data_used.map((signal) => (
                <span key={signal} className="rounded-full bg-primary/10 px-3 py-1 text-xs text-primary">
                  {signal}
                </span>
              ))}
            </div>
          </div>
        </motion.div>
      ) : null}

      <div className="grid md:grid-cols-2 gap-6">
        <div className="glass-card rounded-2xl p-6 space-y-4">
          <h3 className="font-semibold flex items-center gap-2">
            <TrendingUp className="h-5 w-5 text-primary" />
            Price Trend Context
          </h3>
          {trend ? (
            <>
              <p className="text-sm">Trend: <span className="font-semibold">{trend.trend}</span></p>
              <p className="text-sm">Change: <span className="font-semibold">{trend.change_percent.toFixed(2)}%</span></p>
              <p className="text-sm">Current Price: <span className="font-semibold">{trend.current_price.toFixed(2)}</span></p>
              <p className="text-sm">Average Price: <span className="font-semibold">{trend.average_price.toFixed(2)}</span></p>
            </>
          ) : (
            <p className="text-sm text-muted-foreground">No trend data available yet.</p>
          )}
        </div>

        <div className="glass-card rounded-2xl p-6 space-y-4">
          <h3 className="font-semibold flex items-center gap-2">
            <Building2 className="h-5 w-5 text-primary" />
            Supplier Context
          </h3>
          {supplier?.best_supplier ? (
            <>
              <p className="text-sm">Supplier: <span className="font-semibold">{supplier.best_supplier.supplier_name}</span></p>
              <p className="text-sm">Rating: <span className="font-semibold">{supplier.best_supplier.rating.toFixed(1)} / 5</span></p>
              <p className="text-sm">Unit Price: <span className="font-semibold">{supplier.best_supplier.unit_price.toFixed(2)} {supplier.best_supplier.currency}</span></p>
            </>
          ) : (
            <p className="text-sm text-muted-foreground">No supplier recommendation available.</p>
          )}
        </div>
      </div>

      {decision ? (
        <div className="glass-card rounded-2xl p-6">
          <h3 className="font-semibold mb-3 flex items-center gap-2">
            <ShoppingCart className="h-5 w-5 text-primary" />
            Latest Purchase Decision ID
          </h3>
          <p className="text-sm text-muted-foreground">Purchase record #{decision.purchase_id} saved in decision history.</p>
        </div>
      ) : null}
    </div>
  );
};

export default InsightsPage;
