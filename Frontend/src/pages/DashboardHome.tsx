import { useEffect, useMemo, useState } from "react";
import {
  TrendingUp,
  TrendingDown,
  DollarSign,
  Percent,
  Package,
  BarChart2,
  AlertTriangle,
  Clock3,
} from "lucide-react";
import {
  LineChart,
  Line,
  BarChart,
  Bar,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from "recharts";
import { motion } from "framer-motion";
import { Button } from "@/components/ui/button";

type KPIResponse = {
  total_revenue: number;
  total_profit: number;
  total_products: number;
  avg_profit_margin: number;
};

type DashboardResponse = {
  kpis: KPIResponse;
  sales_trend: Array<Record<string, unknown>>;
  top_products: Array<Record<string, unknown>>;
  low_performing_products: Array<Record<string, unknown>>;
  category_distribution: Array<Record<string, unknown>>;
  dead_stock: Array<Record<string, unknown>>;
  insights: string[];
};

type RecommendationResponse = {
  action: "BUY" | "HOLD" | "DELAY";
  reason: string;
  confidence: number;
  decision: string;
  insights: string;
  data_used: string[];
  stock_analysis?: Record<string, unknown>;
};

type PriceTrendPoint = {
  date: string;
  market_price: number;
};

type PriceTrendResponse = {
  product_id: string;
  trend: "UP" | "DOWN" | "FLAT";
  change_percent: number;
  current_price: number;
  average_price: number;
  history: PriceTrendPoint[];
};

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";
const PIE_COLORS = ["hsl(230,80%,56%)", "hsl(152,60%,42%)", "hsl(38,92%,50%)", "hsl(265,70%,58%)", "hsl(220,10%,70%)"];

const formatCurrency = (value: number) => `INR ${Number(value || 0).toLocaleString(undefined, { maximumFractionDigits: 2 })}`;
const formatPercent = (value: number) => `${(Number(value || 0) * 100).toFixed(2)}%`;

const DashboardHome = () => {
  const [dashboard, setDashboard] = useState<DashboardResponse | null>(null);
  const [recommendation, setRecommendation] = useState<RecommendationResponse | null>(null);
  const [priceTrend, setPriceTrend] = useState<PriceTrendResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const fetchDashboard = async () => {
    setLoading(true);
    setErrorMessage(null);

    try {
      const response = await fetch(`${API_BASE_URL}/dashboard`);
      const data = await response.json();
      if (!response.ok) {
        const detail = typeof data?.detail === "string" ? data.detail : "Failed to load dashboard.";
        throw new Error(detail);
      }

      const dashboardPayload = data as DashboardResponse;
      setDashboard(dashboardPayload);

      const topProduct = String(dashboardPayload.top_products?.[0]?.product_name || "").trim();
      if (!topProduct) {
        setRecommendation(null);
        setPriceTrend(null);
        return;
      }

      const encodedProduct = encodeURIComponent(topProduct);
      const [recommendationResponse, trendResponse] = await Promise.all([
        fetch(`${API_BASE_URL}/recommendation/${encodedProduct}`),
        fetch(`${API_BASE_URL}/price-trend/${encodedProduct}`),
      ]);

      if (recommendationResponse.ok) {
        setRecommendation((await recommendationResponse.json()) as RecommendationResponse);
      } else {
        setRecommendation(null);
      }

      if (trendResponse.ok) {
        setPriceTrend((await trendResponse.json()) as PriceTrendResponse);
      } else {
        setPriceTrend(null);
      }
    } catch (error) {
      const message = error instanceof Error ? error.message : "Failed to load dashboard.";
      setErrorMessage(message);
      setDashboard(null);
      setRecommendation(null);
      setPriceTrend(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void fetchDashboard();
  }, []);

  const kpiCards = useMemo(() => {
    const kpi = dashboard?.kpis;
    if (!kpi) {
      return [];
    }

    return [
      {
        label: "Total Revenue",
        value: formatCurrency(kpi.total_revenue),
        icon: DollarSign,
        trendLabel: "Revenue",
        positive: true,
        color: "from-primary to-accent",
      },
      {
        label: "Total Profit",
        value: formatCurrency(kpi.total_profit),
        icon: TrendingUp,
        trendLabel: "Profit",
        positive: kpi.total_profit >= 0,
        color: "from-emerald-500 to-teal-500",
      },
      {
        label: "Avg Profit Margin",
        value: formatPercent(kpi.avg_profit_margin),
        icon: Percent,
        trendLabel: "Margin",
        positive: kpi.avg_profit_margin >= 0.2,
        color: "from-amber-500 to-orange-500",
      },
      {
        label: "Tracked Products",
        value: `${kpi.total_products}`,
        icon: Package,
        trendLabel: "Coverage",
        positive: kpi.total_products > 0,
        color: "from-violet-500 to-fuchsia-500",
      },
    ];
  }, [dashboard]);

  const salesTrendData = useMemo(() => {
    if (!dashboard?.sales_trend?.length) {
      return [];
    }

    return dashboard.sales_trend.map((point) => {
      const rawDate = String(point.date || "");
      return {
        date: rawDate.length >= 10 ? rawDate.slice(5) : rawDate,
        revenue: Number(point.total_revenue || 0),
        profit: Number(point.total_profit || 0),
      };
    });
  }, [dashboard]);

  const marketTrendData = useMemo(() => {
    if (!priceTrend?.history?.length) {
      return [];
    }

    return priceTrend.history.map((point) => ({
      date: point.date.length >= 10 ? point.date.slice(5) : point.date,
      market_price: Number(point.market_price || 0),
    }));
  }, [priceTrend]);

  const topProducts = useMemo(() => {
    if (!dashboard?.top_products?.length) {
      return [];
    }

    return dashboard.top_products.map((product) => ({
      name: String(product.product_name || "Unknown"),
      revenue: Number(product.total_revenue || 0),
      quantity: Number(product.total_quantity || 0),
      profit: Number(product.total_profit || 0),
    }));
  }, [dashboard]);

  const categoryData = useMemo(() => {
    if (!dashboard?.category_distribution?.length) {
      return [];
    }

    return dashboard.category_distribution.map((category) => ({
      name: String(category.category || "Unknown"),
      value: Number(category.total_revenue || 0),
    }));
  }, [dashboard]);

  const alerts = useMemo(() => {
    const items: string[] = [];

    (dashboard?.insights || []).forEach((insight) => {
      if (insight) {
        items.push(insight);
      }
    });

    if (priceTrend?.trend === "UP" && priceTrend.change_percent > 8) {
      items.push(
        `PRICE SPIKE: ${priceTrend.product_id} rose ${priceTrend.change_percent.toFixed(2)}% in the latest trend window.`,
      );
    }

    const lowStockAlert = Boolean(recommendation?.stock_analysis?.low_stock_alert);
    if (lowStockAlert) {
      items.push("LOW STOCK ALERT: Recent usage suggests near-term procurement is required.");
    }

    return Array.from(new Set(items)).slice(0, 6);
  }, [dashboard, priceTrend, recommendation]);

  return (
    <div className="space-y-6">
      <div className="flex items-start justify-between gap-4 flex-wrap">
        <div>
          <h1 className="text-2xl font-bold">Vendor Decision Dashboard</h1>
          <p className="text-muted-foreground text-sm">Market trends, supplier intelligence, and purchase actions in one view.</p>
        </div>
        <Button variant="outline" size="sm" onClick={() => void fetchDashboard()} disabled={loading}>
          Refresh
        </Button>
      </div>

      {loading ? (
        <div className="glass-card rounded-2xl p-6 text-sm text-muted-foreground">Loading dashboard intelligence...</div>
      ) : null}

      {errorMessage ? (
        <div className="rounded-xl border border-destructive/40 bg-destructive/10 p-4 text-sm text-destructive flex items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <AlertTriangle className="h-4 w-4" />
            <span>{errorMessage}</span>
          </div>
          <Button variant="outline" size="sm" onClick={() => void fetchDashboard()}>
            Retry
          </Button>
        </div>
      ) : null}

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {kpiCards.map((kpi, i) => (
          <motion.div
            key={kpi.label}
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: i * 0.08 }}
            className="glass-card rounded-2xl p-5 space-y-3"
          >
            <div className="flex items-center justify-between">
              <span className="text-sm text-muted-foreground">{kpi.label}</span>
              <div className={`h-9 w-9 rounded-xl bg-gradient-to-br ${kpi.color} flex items-center justify-center`}>
                <kpi.icon className="h-4 w-4 text-primary-foreground" />
              </div>
            </div>
            <div className="flex items-end gap-2">
              <span className="text-2xl font-bold">{kpi.value}</span>
              <span className={`text-xs font-medium flex items-center gap-0.5 ${kpi.positive ? "text-success" : "text-destructive"}`}>
                {kpi.positive ? <TrendingUp className="h-3 w-3" /> : <TrendingDown className="h-3 w-3" />}
                {kpi.trendLabel}
              </span>
            </div>
          </motion.div>
        ))}
      </div>

      <div className="grid lg:grid-cols-2 gap-6">
        <div className="glass-card rounded-2xl p-6">
          <h3 className="font-semibold mb-4">Revenue vs Profit Trend</h3>
          <ResponsiveContainer width="100%" height={280}>
            <LineChart data={salesTrendData}>
              <CartesianGrid strokeDasharray="3 3" stroke="hsl(220,13%,91%)" />
              <XAxis dataKey="date" tick={{ fontSize: 12 }} stroke="hsl(220,10%,46%)" />
              <YAxis tick={{ fontSize: 12 }} stroke="hsl(220,10%,46%)" />
              <Tooltip contentStyle={{ borderRadius: 12, border: "1px solid hsl(220,13%,91%)" }} />
              <Legend />
              <Line type="monotone" dataKey="revenue" stroke="hsl(230,80%,56%)" strokeWidth={2.5} dot={{ r: 4 }} />
              <Line type="monotone" dataKey="profit" stroke="hsl(265,70%,58%)" strokeWidth={2.5} dot={{ r: 4 }} />
            </LineChart>
          </ResponsiveContainer>
        </div>

        <div className="glass-card rounded-2xl p-6">
          <h3 className="font-semibold mb-4">Market Price Trend</h3>
          <ResponsiveContainer width="100%" height={280}>
            <LineChart data={marketTrendData}>
              <CartesianGrid strokeDasharray="3 3" stroke="hsl(220,13%,91%)" />
              <XAxis dataKey="date" tick={{ fontSize: 12 }} stroke="hsl(220,10%,46%)" />
              <YAxis tick={{ fontSize: 12 }} stroke="hsl(220,10%,46%)" />
              <Tooltip contentStyle={{ borderRadius: 12, border: "1px solid hsl(220,13%,91%)" }} />
              <Line type="monotone" dataKey="market_price" stroke="hsl(152,60%,42%)" strokeWidth={2.5} dot={{ r: 3 }} />
            </LineChart>
          </ResponsiveContainer>
          {!marketTrendData.length ? (
            <p className="text-xs text-muted-foreground mt-3">Upload data to initialize market price history.</p>
          ) : null}
        </div>
      </div>

      <div className="grid lg:grid-cols-2 gap-6">
        <div className="glass-card rounded-2xl p-6">
          <h3 className="font-semibold mb-4">Top Products by Revenue</h3>
          <ResponsiveContainer width="100%" height={280}>
            <BarChart data={topProducts.slice(0, 8)}>
              <CartesianGrid strokeDasharray="3 3" stroke="hsl(220,13%,91%)" />
              <XAxis dataKey="name" tick={{ fontSize: 11 }} stroke="hsl(220,10%,46%)" />
              <YAxis tick={{ fontSize: 12 }} stroke="hsl(220,10%,46%)" />
              <Tooltip contentStyle={{ borderRadius: 12, border: "1px solid hsl(220,13%,91%)" }} />
              <Bar dataKey="revenue" radius={[8, 8, 0, 0]} fill="hsl(230,80%,56%)" />
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="glass-card rounded-2xl p-6">
          <h3 className="font-semibold mb-4">Category Revenue Distribution</h3>
          <ResponsiveContainer width="100%" height={280}>
            <PieChart>
              <Pie data={categoryData} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={95} strokeWidth={2}>
                {categoryData.map((_, i) => (
                  <Cell key={`category-${i}`} fill={PIE_COLORS[i % PIE_COLORS.length]} />
                ))}
              </Pie>
              <Tooltip contentStyle={{ borderRadius: 12 }} />
              <Legend />
            </PieChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="grid lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 glass-card rounded-2xl p-6 space-y-4">
          <h3 className="font-semibold mb-2 flex items-center gap-2">
            <BarChart2 className="h-5 w-5 text-primary" />
            Recommended Action
          </h3>

          {recommendation ? (
            <div className="space-y-3">
              <div className="flex items-center gap-2 text-sm">
                <span className="rounded-lg bg-primary/10 px-2 py-1 font-semibold text-primary">{recommendation.action}</span>
                <span className="text-muted-foreground">
                  Confidence {(recommendation.confidence * 100).toFixed(0)}%
                </span>
              </div>
              <p className="text-sm leading-relaxed">{recommendation.reason}</p>
              <p className="text-xs text-muted-foreground">{recommendation.insights}</p>
            </div>
          ) : (
            <p className="text-sm text-muted-foreground">No recommendation available yet. Upload product data to generate actions.</p>
          )}
        </div>

        <div className="glass-card rounded-2xl p-6">
          <h3 className="font-semibold mb-4 flex items-center gap-2">
            <Clock3 className="h-5 w-5 text-primary" />
            Alerts
          </h3>
          <div className="space-y-2">
            {alerts.length ? (
              alerts.map((alert) => (
                <div key={alert} className="rounded-xl bg-secondary/50 p-3 text-sm">
                  {alert}
                </div>
              ))
            ) : (
              <p className="text-sm text-muted-foreground">No active alerts.</p>
            )}
          </div>
        </div>
      </div>

      <div className="glass-card rounded-2xl p-6 overflow-x-auto">
        <h3 className="font-semibold mb-4">Vendor Stock Snapshot</h3>
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-border text-left text-muted-foreground">
              <th className="pb-3 font-medium">Product</th>
              <th className="pb-3 font-medium text-right">Quantity</th>
              <th className="pb-3 font-medium text-right">Revenue</th>
              <th className="pb-3 font-medium text-right">Profit</th>
            </tr>
          </thead>
          <tbody>
            {topProducts.slice(0, 10).map((row) => (
              <tr key={row.name} className="border-b border-border/50 last:border-0 hover:bg-secondary/30 transition-colors">
                <td className="py-3 font-medium">{row.name}</td>
                <td className="py-3 text-right">{row.quantity.toFixed(2)}</td>
                <td className="py-3 text-right">{formatCurrency(row.revenue)}</td>
                <td className="py-3 text-right text-success">{formatCurrency(row.profit)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {!topProducts.length ? (
          <p className="text-sm text-muted-foreground mt-4">No product-level data available yet.</p>
        ) : null}
      </div>
    </div>
  );
};

export default DashboardHome;
