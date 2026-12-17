#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Nov 20 14:11:48 2026

@author: bernardj
"""
import os
import tempfile

#-------------------------------------------------------------------------
# PATHS ------------------------------------------------------------------
#-------------------------------------------------------------------------
# Paths needed to be defined
OCS_ROOT_PATH = "/home/bernardj/Data/Geo/LandCover/OCS_IGN"
LIDAR_ROOT_PATH = "/home/bernardj/Data/Geo/LiDAR-HD"

# Already set paths
curdir = os.path.dirname(os.path.realpath(__file__))
OCS_FOLDER_BASENAME = "OCS-GE_2-0__GPKG_LAMB93_D{0}_*"
OCS_DATA_RELATIVE_PATH = os.path.join("OCS-GE","1_DONNEES_LIVRAISON_*",
                                      "OCSGE_2-0_GPKG_LAMB93_*", "OCCUPATION_SOL.gpkg")
OCS_METADATA_RELATIVE_PATH = os.path.join("OCS-GE","3_SUPPLEMENTS_LIVRAISON_*", 
                                          "NomenclatureOCSGE.csv")
OCS_COMBINATION_STATISTICS = os.path.abspath(
    os.path.join(curdir, "Resources", "OCS_combination_stats.csv")
    )
OCS_COMBINATION_CORRESPONDENCES = os.path.abspath(
    os.path.join(curdir, "Resources", "OCS_GeoClimate_correspondences.csv")
    )
TEMPORARY_DIRECTORY = tempfile.tempdir

#-------------------------------------------------------------------------
# OTHER VARIABLES --------------------------------------------------------
#-------------------------------------------------------------------------

# List of departments that will be used as representative of 
# all land cover and land use combinations
REPRESENTATIVE_DEPARTMENTS = ["006","021","073"]

# Assign no data value
QGIS_NODATA = -999

# Define the IGN values for the vegetation and building classes in the LIDAR data
IGN_LID_VEG_CLASS_VAL = ["4", "5"]
IGN_LID_BUILD_CLASS_VAL = ["6"]
# Same for the Swiss LIDAR data
CH_LID_VEG_CLASS_VAL = ["3"]
CH_LID_BUILD_CLASS_VAL = ["6"]


# Point density threshold for setting a pixel to a given LIDAR type
DENSE_THRESH = 0.15

# Percentile used to calculate vegetation tree height and building height
VEG_HEIGHT_PERC = 0.9

# Convert vegetation height to a GeoClimate height_class
VEG_HEIGHT_CLASS = {"low": 0.4, "medium": 3, "high": 100}

# Whether or not defined types should be replaced in building types
REPLACE_DEFINE_BUILD_TYPE = True

# MNT resolution
IGN_MNT_RES = 0.5
IGN_MNT_SRID = 2154


# LIDAR BASE NAME
IGN_LIDAR_PREFIX = "LHD_FXX_"
IGN_LIDAR_SUFFIX = "_PTS_LAMB93_IGN69"
IGN_MNT_SUFFIX = "_MNT_O_0M50_LAMB93_IGN69"
IGN_MNS_SUFFIX = "_MNS_O_0M50_LAMB93_IGN69"

# IGN file extension
IGN_LIDAR_EXT = ".copc.laz"
IGN_MNT_EXT = ".tif"
IGN_MNS_EXT = ".tif"

# Potential combinations of data
COMBI_DATA = {
    "building": {"height_roof": ["input", "lidar", "ocs"],
                 "type": ["input", "ocs all", "ocs undefined"]},
    "vegetation": {"all": ["input", "input+lidar",
                           "ocs", "ocs+lidar",
                           "lidar"]},
    "impervious": {"all": ["input", "ocs"]},
    "water": {"all": ["input", "ocs"]}
    }

# DATASET TYPES
DATASETS = {"LIDAR": "LIDAR", "OCS" : "OCS"}

# Grid resolution
GRID_CELL_SIZE = 100