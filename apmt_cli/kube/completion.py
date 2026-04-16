from .utils import get_all_namespaces, get_app_labels


def app_label_completer(prefix, parsed_args, **kwargs):
    """Completer function for app labels based on a given namespace.

    This function is designed to be used with a command-line argument parsing
    library (like argcomplete) to provide shell completions for application labels.
    It checks if a 'namespace' has already been specified in the parsed
    arguments. If so, it fetches and returns the corresponding app labels.
    Otherwise, it returns an empty list.

    Args:
        prefix (str): The prefix text of the word being completed.
        parsed_args (argparse.Namespace): The namespace object containing
            the parsed arguments so far. Expected to have a 'namespace'
            attribute.
        **kwargs: Additional keyword arguments passed by the completer.

    Returns:
        list[str]: A list of app label strings for completion if a namespace
            is available, otherwise an empty list.
    """
    if hasattr(parsed_args, "namespace") and parsed_args.namespace:
        return get_app_labels(parsed_args.namespace)
    return []


def namespace_completer(prefix, parsed_args, **kwargs):
    """Completer function for namespace arguments.

    This function is designed to be used with the `argcomplete` library to provide
    shell completion for namespace arguments. It fetches and returns a list of all
    available namespaces.

    Args:
        prefix (str): The prefix text of the word being completed.
        parsed_args (argparse.Namespace): An object containing the arguments
            that have already been parsed.
        **kwargs: Additional keyword arguments passed by the completer.

    Returns:
        list[str]: A list of all available namespace strings for completion.

    """
    return get_all_namespaces()
