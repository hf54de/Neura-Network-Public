"""Bounded, read-only monitoring of sustained lack of training progress."""
from collections import deque
import math
from statistics import median


class PlateauMonitor:
    """Observe completed epochs; never change training parameters or results."""

    MINIMUM_EPOCHS = 1000
    SAMPLE_EPOCHS = 10
    RELATIVE_PROGRESS = 0.01

    def __init__(self):
        self.samples = deque(maxlen=5)
        self.last_epoch = None
        self.sample_epoch = None
        self.progress_epoch = None
        self.reference_mean = None
        self.reference_maximum = None
        self.warning = False

    def update(self, epoch, mean_error, maximum_error, error_limit):
        values = (mean_error, maximum_error, error_limit)
        if (not isinstance(epoch, int) or isinstance(epoch, bool) or epoch < 1
                or not all(isinstance(value, (int, float))
                           and not isinstance(value, bool) and math.isfinite(value)
                           for value in values)
                or min(mean_error, maximum_error) < 0.0 or error_limit <= 0.0
                or (self.last_epoch is not None and epoch <= self.last_epoch)):
            return self.warning
        self.last_epoch = epoch

        # Reaching the actual training target takes precedence over smoothing.
        if mean_error <= error_limit:
            self.warning = False
            self.progress_epoch = epoch
            return False

        if self.sample_epoch is None or epoch - self.sample_epoch >= self.SAMPLE_EPOCHS:
            self.sample_epoch = epoch
            self.samples.append((mean_error, maximum_error))
            if self.reference_mean is None:
                self.reference_mean, self.reference_maximum = mean_error, maximum_error
                self.progress_epoch = epoch
            if len(self.samples) == self.samples.maxlen:
                filtered_mean = median(point[0] for point in self.samples)
                filtered_maximum = median(point[1] for point in self.samples)
                mean_progress = (self.reference_mean > 0.0 and
                    filtered_mean <= self.reference_mean * (1.0 - self.RELATIVE_PROGRESS))
                maximum_progress = (self.reference_maximum > 0.0 and
                    filtered_maximum <= self.reference_maximum * (1.0 - self.RELATIVE_PROGRESS))
                if mean_progress or maximum_progress:
                    if mean_progress:
                        self.reference_mean = filtered_mean
                    if maximum_progress:
                        self.reference_maximum = filtered_maximum
                    self.progress_epoch = epoch

        self.warning = (
            len(self.samples) == self.samples.maxlen
            and epoch - self.progress_epoch >= self.MINIMUM_EPOCHS
        )
        return self.warning
