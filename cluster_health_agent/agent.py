"""Base Agent class for cluster health agents."""

import logging


class Agent:
    """
    An abstract superclass for cluster health Agents.
    Used to log messages in a way that can identify each Agent.
    """

    # Foreground colors
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    MAGENTA = "\033[35m"
    CYAN = "\033[36m"
    WHITE = "\033[37m"

    # Background color
    BG_BLACK = "\033[40m"

    # Reset code
    RESET = "\033[0m"

    name: str = ""
    color: str = "\033[37m"

    def log(self, message: str) -> None:
        """Log this as an info message, identifying the agent."""
        color_code = self.BG_BLACK + self.color
        logging.info(color_code + f"[{self.name}] {message}" + self.RESET)
