// src/pages/FunctionPageWrapper.jsx
/**
 * FunctionPageWrapper - Wrapper permettant de basculer entre:
 * - SimpleFunctionPage (vue simplifiee pour utilisateurs non-dev)
 * - PublicFunctionPage (vue complete pour developpeurs)
 *
 * Par défaut:
 * - Si l'utilisateur est en mode développeur (ui.is_developer) → PublicFunctionPage
 * - Sinon → SimpleFunctionPage
 * - URL param ?view=simple ou ?view=dev peut forcer le mode
 */
import React from "react";
import { useSearchParams } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import { useSettings } from "@/settings";

import SimpleFunctionPage from "./SimpleFunctionPage";
import PublicFunctionPage from "./PublicFunctionPage";

export default function FunctionPageWrapper() {
  const [searchParams] = useSearchParams();
  const { settings } = useSettings();

  // Check if user is in developer mode
  const isDeveloper = !!settings?.["ui.is_developer"];

  // URL param can override the default mode
  const urlMode = searchParams.get("view");

  // Priority: URL param > user setting
  let viewMode;
  if (urlMode === "dev") {
    viewMode = "dev";
  } else if (urlMode === "simple") {
    viewMode = "simple";
  } else {
    // Default based on user setting
    viewMode = isDeveloper ? "dev" : "simple";
  }

  return (
    <div className="relative">
      {/* Content with animated transition */}
      <AnimatePresence mode="wait">
        {viewMode === "simple" ? (
          <motion.div
            key="simple"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.3 }}
          >
            <SimpleFunctionPage />
          </motion.div>
        ) : (
          <motion.div
            key="dev"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.3 }}
          >
            <PublicFunctionPage />
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
