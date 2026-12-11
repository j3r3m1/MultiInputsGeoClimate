#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Mon Nov 30 14:36:04 2026

@author: bernardj
"""
import os
from qgis.core import QgsUserProfileManager
from qgis.PyQt.QtCore import QCoreApplication, QStandardPaths

from GlobalVariables import IGN_LIDAR_PREFIX, IGN_LIDAR_SUFFIX, IGN_MNT_SRID,\
    IGN_LID_BUILD_CLASS_VAL, IGN_LID_VEG_CLASS_VAL, DATASETS

def get_home_plugin_path(qgis_version, profile_name=None):

    # Validate QGIS version
    if str(qgis_version) not in ("3", "4"):
        raise ValueError("QGIS version must be 3 or 4")

    version = str(qgis_version)

    # Reproduce QGIS application identity for Qt
    QCoreApplication.setOrganizationName("QGIS")
    QCoreApplication.setApplicationName("QGIS" + version)

    # Find the OS-specific QGIS configuration directory
    config_path = os.environ.get("QGIS_CUSTOM_CONFIG_PATH")

    if not config_path:
        if hasattr(QStandardPaths, "StandardLocation"):
            location = QStandardPaths.StandardLocation.AppDataLocation
        else:
            location = QStandardPaths.AppDataLocation
        config_path = QStandardPaths.writableLocation(
            location
        )

    # Find the profiles directory
    profiles_path = os.path.join(config_path, "profiles")

    # Initialize profile manager
    manager = QgsUserProfileManager(profiles_path)

    # Determine profile
    if profile_name is None:
        if hasattr(manager, "lastProfileName"):
            profile_name = manager.lastProfileName()

        if not profile_name:
            profile_name = manager.defaultProfileName()

    # Build plugin path
    plugin_path = os.path.join(
        profiles_path,
        profile_name,
        "python",
        "plugins"
    )

    if not os.path.isdir(plugin_path):
        raise FileNotFoundError(
            "Plugin directory not found: " + plugin_path
        )

    return plugin_path


def get_tile_id(file_name, provider = "IGN"):
    if provider == "IGN":
        tile_id = file_name.split(IGN_LIDAR_PREFIX)[1].split(IGN_LIDAR_SUFFIX)[0]
    return tile_id

def get_out_dir(output_dir, dataset):
    if dataset in DATASETS.values():
        return os.path.join(output_dir, dataset)
    
def get_out_build_path(output_dir, dataset):
    if dataset in DATASETS.values():
        return os.path.join(get_out_dir(output_dir, dataset), "building.fgb")
    
def get_out_veg_path(output_dir, dataset):
    if dataset in DATASETS.values():
        return os.path.join(get_out_dir(output_dir, dataset), "vegetation.fgb")

def get_lidar_info(provider):
    if provider == "IGN":
        return IGN_MNT_SRID, IGN_LID_BUILD_CLASS_VAL, IGN_LID_VEG_CLASS_VAL