// frontend/pages/_app/+Page.jsx

export default function Page() {
  // Le vrai rendu est fait par onRenderHtml / onRenderClient
  // On retourne un placeholder (vpssr l’ignore si onRenderHtml renvoie documentHtml)
  return null;
}

// Route “toujours vrai” qui matche toutes les URLs
export const route = (pageContext) => true;
