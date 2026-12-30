"use client";

import { usePathname } from "next/navigation";
import { useReportWebVitals } from "next/web-vitals";
import { useEffect } from "react";
import { newAction, pathPattern, startTelemetry, track, trackError, underLimit } from "@/lib/telemetry";

const WEB_VITALS = ["LCP", "INP", "CLS", "TTFB", "FCP"];

let previousRoute: string | null = null;

const onWebVital = (metric: { name: string; value: number; rating?: string }) => {
  if (!WEB_VITALS.includes(metric.name)) return;
  track("web_vital_recorded", {
    route: pathPattern(window.location.pathname),
    metric: metric.name,
    value: Math.round(metric.value * 1000) / 1000,
    rating: metric.rating,
  });
};

/** Navigation, Web Vitals and uncaught errors for every page. Lives once, in the root layout. */
export function TelemetryListeners() {
  const pathname = usePathname();

  useEffect(() => {
    const onError = (event: ErrorEvent) => trackError(event.error, "error");
    const onRejection = (event: PromiseRejectionEvent) => trackError(event.reason, "unhandled_rejection");
    window.addEventListener("error", onError);
    window.addEventListener("unhandledrejection", onRejection);
    const stop = startTelemetry();
    return () => {
      window.removeEventListener("error", onError);
      window.removeEventListener("unhandledrejection", onRejection);
      stop();
    };
  }, []);

  useEffect(() => {
    const route = pathPattern(pathname);
    if (!underLimit(`page:${route}`, 1, 1_000)) return;
    newAction();
    track("page_viewed", { route, previous_route: previousRoute });
    previousRoute = route;
  }, [pathname]);

  useReportWebVitals(onWebVital);
  return null;
}
