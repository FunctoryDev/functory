import os
import pyperclip

class Node:
    def __init__(self, name, node_type, parent=None):
        self.name = name
        self.type = node_type  # 'dossier' ou 'fichier'
        self.parent = parent
        self.children = []
        self.size = 0  # Nombre de caractères contribué

    def add_child(self, child):
        self.children.append(child)

    def get_relative_path(self, base_path):
        """Retourne le chemin relatif depuis le dossier de base."""
        parts = []
        node = self
        while node.parent is not None:
            parts.insert(0, node.name)
            node = node.parent
        relative_path = os.path.join(*parts) if parts else self.name
        return relative_path.replace(base_path, ".")


def afficher_contenu_dossiers(chemin_dossier, script_name, include_paths):
    # Normalisation des chemins à inclure
    include_set = set(os.path.normpath(p) for p in include_paths)
    found_paths = set()  # chemins trouvés et traités (fichiers ou dossiers)

    contenu_output = []
    root_node = Node(os.path.basename(chemin_dossier) or ".", 'dossier')
    nodes_stack = {chemin_dossier: root_node}

    for root, dirs, files in os.walk(chemin_dossier):
        current_node = nodes_stack[root]
        relative_root = os.path.normpath(os.path.relpath(root, chemin_dossier))  # '.' pour la racine

        # Filtrer les dossiers "génériques" (comme avant)
        dirs[:] = [d for d in dirs if not d.startswith('.') and d not in ('data', 'migrations', 'autodoc')]

        # Déterminer si ce dossier est pertinent (contient ou est dans la chaîne d'un chemin inclus)
        # - Soit ce dossier est directement listé
        # - Soit au moins un chemin inclus commence par ce dossier + "/"
        if relative_root == ".":
            has_selected_descendant = any(
                p != "." for p in include_set
            )
        else:
            has_selected_descendant = any(
                p == relative_root or p.startswith(relative_root + os.sep)
                for p in include_set
            )

        if not has_selected_descendant:
            # On coupe la descente dans ce sous-arbre, aucun fichier sélectionné dedans
            dirs[:] = []
            continue

        # Marquer le dossier comme "trouvé" s'il est explicitement dans include_set
        if relative_root in include_set:
            found_paths.add(relative_root)

        # Ajouter les balises pour le dossier
        dossier_label = relative_root if relative_root != "." else "."
        dossier_str = f"<StartFolder>{dossier_label}\n"
        contenu_output.append(dossier_str)
        current_node.size += len(dossier_str)

        # Préparer les sous-dossiers dans l'arbre de Node, mais seulement ceux qui ont des descendants sélectionnés
        pruned_dirs = []
        for d in dirs:
            dir_path = os.path.join(root, d)
            relative_dir_path = os.path.normpath(os.path.relpath(dir_path, chemin_dossier))

            has_selected_descendant = any(
                p == relative_dir_path or p.startswith(relative_dir_path + os.sep)
                for p in include_set
            )

            if not has_selected_descendant:
                continue  # on n'ajoute pas ce sous-dossier ni ne le parcourt

            dir_node = Node(d, 'dossier', parent=current_node)
            current_node.add_child(dir_node)
            nodes_stack[dir_path] = dir_node
            pruned_dirs.append(d)

        dirs[:] = pruned_dirs

        # Gérer les fichiers
        for fichier in files:
            if fichier.startswith('.'):
                continue

            fichier_path = os.path.join(root, fichier)
            relative_fichier_path = os.path.normpath(os.path.relpath(fichier_path, chemin_dossier))

            # On ne s'intéresse qu'aux fichiers explicitement listés
            if relative_fichier_path not in include_set:
                continue

            # Marquer ce chemin comme trouvé
            found_paths.add(relative_fichier_path)

            # Exclusions automatiques (scripts shell / cpython / messages)
            if fichier.endswith('.sh') or "cpython" in fichier or "messages" in fichier:
                skip_str = f"<NotInThatPrompt>{relative_fichier_path}</NotThatPrompt>\n"
                contenu_output.append(skip_str)
                continue

            # Ignorer le script lui-même, même s'il était listé
            if fichier == script_name:
                skip_str = f"<NotInThatPrompt>{relative_fichier_path}</NotThatPrompt>\n"
                contenu_output.append(skip_str)
                continue

            # Début du bloc fichier
            fichier_str_start = f"<File>{fichier}\n"
            contenu_output.append(fichier_str_start)
            current_node.size += len(fichier_str_start)

            # Créer un noeud pour le fichier
            fichier_node = Node(fichier, 'fichier', parent=current_node)
            current_node.add_child(fichier_node)

            # Contenu du fichier
            try:
                with open(fichier_path, 'r', encoding='utf-8') as f:
                    contenu = f.read().replace('\n', '\\n')  # Remplacer les retours à la ligne
                    contenu_fichier = f"<FileContent>{contenu}\n"
                    contenu_output.append(contenu_fichier)
                    fichier_node.size += len(contenu_fichier)
            except Exception:
                erreur_str = f"<Error>Cant read '{fichier}'\n"
                contenu_output.append(erreur_str)
                fichier_node.size += len(erreur_str)

            fichier_str_end = "<EndFile>\n"
            contenu_output.append(fichier_str_end)
            current_node.size += len(fichier_str_end)

        dossier_str_end = "<EndFolder>\n"
        contenu_output.append(dossier_str_end)
        current_node.size += len(dossier_str_end)

    # Sauvegarder directement dans le presse-papiers
    output_str = ''.join(contenu_output)
    pyperclip.copy(output_str)

    # Calcul des tailles cumulatives pour l'arborescence
    def calculate_cumulative_size(node):
        for child in node.children:
            calculate_cumulative_size(child)
            node.size += child.size
        return node.size

    total_size = calculate_cumulative_size(root_node)

    # Fonction pour filtrer les noeuds (≥ threshold)
    def filter_nodes(node, threshold):
        if node.type == 'fichier':
            return node.size >= threshold
        node.children = [child for child in node.children if filter_nodes(child, threshold)]
        return len(node.children) > 0 or node.size >= threshold

    threshold = total_size * 0.03  # 3%
    filter_nodes(root_node, threshold)

    # Fonction pour trier les enfants par taille décroissante
    def sort_children(node):
        node.children.sort(key=lambda x: x.size, reverse=True)
        for child in node.children:
            sort_children(child)

    sort_children(root_node)

    # Fonction pour afficher l'arborescence avec pourcentages et chemins complets
    def print_tree(node):
        percentage = (node.size / total_size) * 100 if total_size > 0 else 0
        relative_path = node.get_relative_path(chemin_dossier)
        if node.type == 'dossier':
            print(f"{relative_path}/ ({node.size} chars, {percentage:.2f}%)")
            for child in node.children:
                print_tree(child)
        else:
            print(f"{relative_path} ({node.size} chars, {percentage:.2f}%)")

    print("Arborescence des éléments copiés (≥ 3%) :")
    print_tree(root_node)

    # Affiche la longueur de la chaîne copiée dans le presse-papiers
    print(f"Longueur de la chaîne copiée dans le presse-papiers : {len(output_str)}")

    # Notifier les chemins non trouvés
    missing_paths = sorted(include_set - found_paths)
    for path in missing_paths:
        print(f"[WARN] Chemin sélectionné introuvable dans le projet : {path}")


# Utilisation du script
if __name__ == "__main__":
    chemin_dossier = os.path.dirname(os.path.abspath(__file__))  # Le script est dans le dossier à lister
    script_name = os.path.basename(__file__)  # Nom du script lui-même

    # Liste DES CHEMINS À INCLURE (relatifs à chemin_dossier)
    include_paths = [

        "frontend/server.js",
        "frontend/index.html",
        "frontend/src/entry-server.jsx",
        "frontend/src/entry-client.jsx",
        "frontend/src/App.jsx",
        "frontend/src/lib/seo.js",
        "frontend/src/settings.jsx",
        "frontend/src/app-ctx.jsx",
        "frontend/src/hooks/useSsrListPage.js",

    ]

    afficher_contenu_dossiers(chemin_dossier, script_name, include_paths)
