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

def afficher_contenu_dossiers(chemin_dossier, script_name, skip_list):
    contenu_output = []
    root_node = Node(os.path.basename(chemin_dossier), 'dossier')
    nodes_stack = {chemin_dossier: root_node}

    for root, dirs, files in os.walk(chemin_dossier):
        # Exclure les dossiers cachés sauf 'data' et le dossier "backtests"
        dirs[:] = [d for d in dirs if not d.startswith('.') and d != 'data' and d != 'migrations' and d != 'autodoc']

        current_node = nodes_stack[root]
        relative_root = os.path.relpath(root, chemin_dossier)

        # Si le dossier courant est dans skip_list, le marquer et continuer
        if relative_root in skip_list:
            skip_str = f"<NotInThatPrompt>{relative_root}</NotThatPrompt>\n"
            contenu_output.append(skip_str)
            continue

        # Ajouter les balises pour le dossier
        dossier_str = f"<StartFolder>{relative_root}\n"
        contenu_output.append(dossier_str)
        current_node.size += len(dossier_str)

        for fichier in files:

            if fichier.startswith('.'):
                continue

             # Exclure les scripts shell
            if fichier.endswith('.sh'):
                relative_fichier_path = os.path.relpath(os.path.join(root, fichier), chemin_dossier)
                skip_str = f"<NotInThatPrompt>{relative_fichier_path}</NotThatPrompt>\n"
                contenu_output.append(skip_str)
                continue

            # *** Début de la modification pour exclure les fichiers contenant "cpython" ***
            if "cpython" in fichier:
                relative_fichier_path = os.path.relpath(os.path.join(root, fichier), chemin_dossier)
                skip_str = f"<NotInThatPrompt>{relative_fichier_path}</NotThatPrompt>\n"
                contenu_output.append(skip_str)
                continue

            if "messages" in fichier:
                relative_fichier_path = os.path.relpath(os.path.join(root, fichier), chemin_dossier)
                skip_str = f"<NotInThatPrompt>{relative_fichier_path}</NotThatPrompt>\n"
                contenu_output.append(skip_str)
                continue
            # *** Fin de la modification ***

            fichier_path = os.path.join(root, fichier)
            relative_fichier_path = os.path.relpath(fichier_path, chemin_dossier)

            # Ignorer le script lui-même et les fichiers dans la liste de skip
            if fichier == script_name or relative_fichier_path in skip_list:
                skip_str = f"<NotInThatPrompt>{relative_fichier_path}</NotThatPrompt>\n"
                contenu_output.append(skip_str)
                continue

            fichier_str_start = f"<File>{fichier}\n"
            contenu_output.append(fichier_str_start)
            current_node.size += len(fichier_str_start)

            # Créer un noeud pour le fichier
            fichier_node = Node(fichier, 'fichier', parent=current_node)
            current_node.add_child(fichier_node)

            # Afficher le contenu du fichier
            try:
                with open(fichier_path, 'r', encoding='utf-8') as f:
                    contenu = f.read().replace('\n', '\\n')  # Remplacer les retours à la ligne
                    contenu_fichier = f"<FileContent>{contenu}\n"
                    contenu_output.append(contenu_fichier)
                    fichier_node.size += len(contenu_fichier)
            except Exception as e:
                erreur_str = f"<Error>Cant read '{fichier}'\n"
                contenu_output.append(erreur_str)
                fichier_node.size += len(erreur_str)

            fichier_str_end = "<EndFile>\n"
            contenu_output.append(fichier_str_end)
            current_node.size += len(fichier_str_end)

        dossier_str_end = "<EndFolder>\n"
        contenu_output.append(dossier_str_end)
        current_node.size += len(dossier_str_end)

        # Ajouter les sous-dossiers au stack
        for dir in dirs[:]:  # Copie pour modification en place
            dir_path = os.path.join(root, dir)
            relative_dir_path = os.path.relpath(dir_path, chemin_dossier)

            if relative_dir_path in skip_list:
                skip_str = f"<NotInThatPrompt>{relative_dir_path}</NotThatPrompt>\n"
                contenu_output.append(skip_str)
                dirs.remove(dir)  # Supprime de la liste pour éviter le parcours
                continue

            dir_node = Node(dir, 'dossier', parent=current_node)
            current_node.add_child(dir_node)
            nodes_stack[dir_path] = dir_node  # Ajoute dans le stack des noeuds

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

    # Fonction pour filtrer les noeuds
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

# Utilisation du script
if __name__ == "__main__":
    chemin_dossier = os.path.dirname(os.path.abspath(__file__))  # Le script est dans le dossier à lister
    script_name = os.path.basename(__file__)  # Nom du script lui-même
    skip_list = [

        "__pycache__",

        "sdk",
        "cluster",
        "api_client.py",

        "apis",

        "apis/editor_api.py",
        "s3_api.py",

        "main.py",
        "core.py",
        "windmill_bridge.py",
        "windmill_client.py",

        "py_shim.py",
        "billing.py",
        
        "tests",
        "upload-gateway",
        "alembic",

        #frontend",


        "frontend/alias_scanner.py",
        "frontend/src/index.css",
        "frontend/src/lib",
        "frontend/src/components",
        "frontend/src/static",
        "frontend/src/api-dynamic-doc.html",
        "frontend/src/pyRunner.js",
        "frontend/openapi.json",

        "frontend/node_modules",
        "frontend/package-lock.json",

        "frontend/src/css/landing.css",

        "frontend/src/pages/RunsPage.jsx",
        "frontend/src/pages/Home.jsx",
        "frontend/src/pages/AccountPage.jsx",
        "frontend/src/pages/CatalogPage.jsx",

        #"frontend/src/pages/EditorPage.jsx",
        "frontend/src/pages/EditorPage_cluster.jsx",
        "frontend/src/pages/EditorPage_old.jsx",

        "frontend/src/pages/FunctionDetailPage.jsx",

        #"frontend/src/pages/editor",

        "frontend/src/pages/editor/RequirementsPanel.jsx",

        "frontend/src/pages/editor/FileTree.jsx",

        "frontend/src/pages/PublishPage.jsx",
        

       
    ]  # Liste des fichiers et dossiers à exclure
    afficher_contenu_dossiers(chemin_dossier, script_name, skip_list)