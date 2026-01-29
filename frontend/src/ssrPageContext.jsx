// frontend/src/ssrPageContext.jsx
import React, { createContext, useContext } from "react";

const PageContext = createContext({ pageProps: {} });

export function PageContextProvider({ pageContext, children }) {
  const value = pageContext || { pageProps: {} };
  return (
    <PageContext.Provider value={value}>
      {children}
    </PageContext.Provider>
  );
}

export function usePageContext() {
  return useContext(PageContext) || { pageProps: {} };
}

export default PageContext;
