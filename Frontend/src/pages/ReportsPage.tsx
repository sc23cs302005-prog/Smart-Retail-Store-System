import { useEffect, useMemo, useState } from "react";
import { Download, FileText, TrendingUp, Package, AlertTriangle } from "lucide-react";
import { jsPDF } from "jspdf";
import { Button } from "@/components/ui/button";
import { motion } from "framer-motion";

type KPIResponse = {
  total_revenue: number;
  total_profit: number;
  total_products: number;
  avg_profit_margin: number;
};

type ReportResponse = {
  generated_at: string;
  row_count: number;
  kpis: KPIResponse;
  aggregated_data: Record<string, Array<Record<string, unknown>>>;
  dead_stock: Array<Record<string, unknown>>;
  low_performing_products: Array<Record<string, unknown>>;
};

type ReportKey = "profit-summary" | "top-products" | "inventory-insights";

type ReportCard = {
  key: ReportKey;
  title: string;
  desc: string;
  icon: typeof TrendingUp;
  color: string;
};

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

const reports: ReportCard[] = [
  {
    key: "profit-summary",
    title: "Profit Summary",
    desc: "Complete breakdown of revenue, costs, and net profit margins across all categories.",
    icon: TrendingUp,
    color: "from-primary to-accent",
  },
  {
    key: "top-products",
    title: "Top Products Report",
    desc: "Ranked list of your best-selling and most profitable products with trend data.",
    icon: Package,
    color: "from-emerald-500 to-teal-500",
  },
  {
    key: "inventory-insights",
    title: "Vendor Stock Insights",
    desc: "Vendor stock levels, dead stock alerts, and purchase suggestions based on demand velocity.",
    icon: FileText,
    color: "from-amber-500 to-orange-500",
  },
];

const escapeCsvValue = (value: unknown) => {
  const normalized = value === null || value === undefined ? "" : String(value);
  return `"${normalized.replace(/"/g, '""')}"`;
};

const rowsToCsv = (rows: Array<Record<string, unknown>>) => {
  if (!rows.length) {
    return "No data available\n";
  }

  const keySet = new Set<string>();
  rows.forEach((row) => {
    Object.keys(row).forEach((key) => keySet.add(key));
  });
  const headers = Array.from(keySet);

  const headerLine = headers.map(escapeCsvValue).join(",");
  const dataLines = rows.map((row) => headers.map((header) => escapeCsvValue(row[header])).join(","));
  return [headerLine, ...dataLines].join("\n");
};

const downloadTextFile = (content: string, fileName: string, mimeType: string) => {
  const blob = new Blob([content], { type: mimeType });
  const objectUrl = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = objectUrl;
  link.download = fileName;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(objectUrl);
};

const addPdfLines = (pdf: jsPDF, lines: string[]) => {
  const marginX = 14;
  let y = 28;

  lines.forEach((line) => {
    const wrappedLines = pdf.splitTextToSize(line, 180) as string[];
    wrappedLines.forEach((wrappedLine) => {
      if (y > 280) {
        pdf.addPage();
        y = 20;
      }
      pdf.text(wrappedLine, marginX, y);
      y += 6;
    });
  });
};

const formatPercent = (value: unknown) => `${(Number(value) * 100).toFixed(2)}%`;

const ReportsPage = () => {
  const [reportData, setReportData] = useState<ReportResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const generatedAt = useMemo(() => {
    if (!reportData?.generated_at) {
      return "";
    }
    const date = new Date(reportData.generated_at);
    if (Number.isNaN(date.getTime())) {
      return reportData.generated_at;
    }
    return date.toLocaleString();
  }, [reportData]);

  const fetchReport = async () => {
    setLoading(true);
    setErrorMessage(null);
    try {
      const response = await fetch(`${API_BASE_URL}/report`);
      const data = await response.json();
      if (!response.ok) {
        const detail = typeof data?.detail === "string" ? data.detail : "Failed to load report data.";
        throw new Error(detail);
      }
      setReportData(data as ReportResponse);
    } catch (error) {
      const message = error instanceof Error ? error.message : "Failed to load report data.";
      setErrorMessage(message);
      setReportData(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void fetchReport();
  }, []);

  const getCsvRows = (reportKey: ReportKey) => {
    if (!reportData) {
      return [] as Array<Record<string, unknown>>;
    }

    if (reportKey === "profit-summary") {
      const categoryRows = reportData.aggregated_data.category_distribution || [];
      return [
        { metric: "generated_at", value: reportData.generated_at },
        { metric: "row_count", value: reportData.row_count },
        { metric: "total_revenue", value: reportData.kpis.total_revenue },
        { metric: "total_profit", value: reportData.kpis.total_profit },
        { metric: "total_products", value: reportData.kpis.total_products },
        { metric: "avg_profit_margin", value: reportData.kpis.avg_profit_margin },
        ...categoryRows.map((row) => ({
          metric: `category_${row.category}`,
          total_revenue: row.total_revenue,
          total_profit: row.total_profit,
          total_quantity: row.total_quantity,
        })),
      ];
    }

    if (reportKey === "top-products") {
      return reportData.aggregated_data.product_performance || [];
    }

    const deadStockRows = (reportData.dead_stock || []).map((row) => ({
      section: "dead_stock",
      ...row,
    }));
    const lowPerformingRows = (reportData.low_performing_products || []).map((row) => ({
      section: "low_performing_products",
      ...row,
    }));
    return [...deadStockRows, ...lowPerformingRows];
  };

  const downloadCsvReport = (reportKey: ReportKey) => {
    if (!reportData) {
      return;
    }
    const rows = getCsvRows(reportKey);
    const csvContent = rowsToCsv(rows);
    const fileName = `${reportKey}-${new Date().toISOString().slice(0, 10)}.csv`;
    downloadTextFile(csvContent, fileName, "text/csv;charset=utf-8;");
  };

  const downloadPdfReport = (reportKey: ReportKey) => {
    if (!reportData) {
      return;
    }

    const pdf = new jsPDF();
    const lines: string[] = [
      `Generated At: ${generatedAt || reportData.generated_at}`,
      `Rows Processed: ${reportData.row_count}`,
      `Total Revenue: ${reportData.kpis.total_revenue.toFixed(2)}`,
      `Total Profit: ${reportData.kpis.total_profit.toFixed(2)}`,
      `Total Products: ${reportData.kpis.total_products}`,
      `Average Profit Margin: ${formatPercent(reportData.kpis.avg_profit_margin)}`,
      "",
    ];

    if (reportKey === "profit-summary") {
      pdf.setFontSize(16);
      pdf.text("Profit Summary Report", 14, 18);
      lines.push("Category Summary:");
      (reportData.aggregated_data.category_distribution || []).slice(0, 12).forEach((row) => {
        lines.push(
          `${row.category}: Revenue ${Number(row.total_revenue || 0).toFixed(2)}, Profit ${Number(row.total_profit || 0).toFixed(2)}`,
        );
      });
    }

    if (reportKey === "top-products") {
      pdf.setFontSize(16);
      pdf.text("Top Products Report", 14, 18);
      lines.push("Top Product Performance:");
      (reportData.aggregated_data.product_performance || []).slice(0, 15).forEach((row, index) => {
        lines.push(
          `${index + 1}. ${row.product_name} (${row.category}) - Qty ${Number(row.total_quantity || 0).toFixed(2)}, Revenue ${Number(row.total_revenue || 0).toFixed(2)}, Profit ${Number(row.total_profit || 0).toFixed(2)}`,
        );
      });
    }

    if (reportKey === "inventory-insights") {
      pdf.setFontSize(16);
      pdf.text("Vendor Stock Insights Report", 14, 18);
      lines.push("Dead Stock:");
      (reportData.dead_stock || []).slice(0, 10).forEach((row) => {
        lines.push(
          `${row.product_name}: Last sold ${row.last_sold_date}, Days since sale ${row.days_since_last_sale}`,
        );
      });
      lines.push("");
      lines.push("Low Performing Products:");
      (reportData.low_performing_products || []).slice(0, 10).forEach((row) => {
        lines.push(
          `${row.product_name}: Revenue ${Number(row.total_revenue || 0).toFixed(2)}, Profit ${Number(row.total_profit || 0).toFixed(2)}`,
        );
      });
    }

    pdf.setFontSize(11);
    addPdfLines(pdf, lines);
    pdf.save(`${reportKey}-${new Date().toISOString().slice(0, 10)}.pdf`);
  };

  return (
    <div className="space-y-6 max-w-4xl mx-auto">
      <div>
        <h1 className="text-2xl font-bold">Reports</h1>
        <p className="text-muted-foreground text-sm">Download detailed reports for vendor decision analysis.</p>
        {reportData ? (
          <p className="text-xs text-muted-foreground mt-1">Latest generated report: {generatedAt}</p>
        ) : null}
      </div>

      {loading ? (
        <div className="glass-card rounded-2xl p-6 text-sm text-muted-foreground">Loading report data...</div>
      ) : null}

      {errorMessage ? (
        <div className="rounded-xl border border-destructive/40 bg-destructive/10 p-4 text-sm text-destructive flex items-start justify-between gap-3">
          <div className="flex items-start gap-2">
            <AlertTriangle className="h-4 w-4 mt-0.5" />
            <span>{errorMessage}</span>
          </div>
          <Button variant="outline" size="sm" onClick={() => void fetchReport()}>
            Retry
          </Button>
        </div>
      ) : null}

      <div className="grid gap-6">
        {reports.map((r, i) => (
          <motion.div
            key={r.title}
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: i * 0.1 }}
            className="glass-card-hover rounded-2xl p-6 flex flex-col sm:flex-row items-start sm:items-center gap-4"
          >
            <div className={`h-12 w-12 rounded-xl bg-gradient-to-br ${r.color} flex items-center justify-center shrink-0`}>
              <r.icon className="h-6 w-6 text-primary-foreground" />
            </div>
            <div className="flex-1 space-y-1">
              <h3 className="font-semibold">{r.title}</h3>
              <p className="text-sm text-muted-foreground">{r.desc}</p>
            </div>
            <div className="flex gap-2">
              <Button variant="gradient" size="sm" disabled={!reportData || loading} onClick={() => downloadPdfReport(r.key)}>
                <Download className="h-4 w-4" />
                PDF
              </Button>
              <Button variant="outline" size="sm" disabled={!reportData || loading} onClick={() => downloadCsvReport(r.key)}>
                <Download className="h-4 w-4" />
                CSV
              </Button>
            </div>
          </motion.div>
        ))}
      </div>
    </div>
  );
};

export default ReportsPage;
