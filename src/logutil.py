"""
Colored console logging, adapted from Remian (github.com/BennoCrafter/Remian),
originally from savioxavier/repo-finder-bot.
LOG_LEVEL=DEBUG also shows the logger name and line number.
"""

import logging

from config import LOG_LEVEL

LEVEL = getattr(logging, LOG_LEVEL, logging.INFO)


class CustomFormatter(logging.Formatter):
    """Custom formatter class"""

    grey = "\x1b[38;1m"
    green = "\x1b[42;1m"
    yellow = "\x1b[43;1m"
    red = "\x1b[41;1m"
    bold_red = "\x1b[31;1m"
    reset = "\x1b[0m"

    COLORS = {
        logging.DEBUG: green,
        logging.INFO: grey,
        logging.WARNING: yellow,
        logging.ERROR: red,
        logging.CRITICAL: bold_red,
    }
    FORMAT = (
        "[%(asctime)s][%(levelname)-7s][%(name)-14s][%(lineno)4s] %(message)s"
        if LEVEL <= logging.DEBUG
        else "[%(asctime)s][%(levelname)7s] %(message)s"
    )

    def format(self, record: logging.LogRecord) -> str:
        log_fmt = self.COLORS.get(record.levelno, "") + self.FORMAT + self.reset
        return logging.Formatter(log_fmt, datefmt="%Y-%m-%d %H:%M:%S").format(record)


def get_logger(name: str) -> logging.Logger:
    """Logger with the colored console handler; safe to call more than once per name"""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(CustomFormatter())
        logger.addHandler(handler)
        logger.propagate = False
    logger.setLevel(LEVEL)
    return logger
