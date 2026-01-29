// pages/catalog/+onBeforeRender.js (schéma)
export async function onBeforeRender(pageContext) {
  // tu lis tab/q depuis l'URL, tu calcules mode
  // tu appelles la même API que le front (search/trending/etc.)

  return {
    pageContext: {
      pageProps: {
        initialItems,        // Array d’items pour le premier écran
        initialNextOffset,   // offset suivant pour "Load more"
      },
    },
  };
}
