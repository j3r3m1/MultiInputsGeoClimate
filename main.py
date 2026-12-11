#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""


The first step is to download the data for all the study areas you will
use. For each study area:
    1. Define the zone of interest (using a single polygon) and save as a vector a file ,
    2. Download the topographic building data for this zone of interest
    3. Download the OCS data for this zone of interest

The second step is to define correspondance between the OCS types and
the GeoClimate ones. This has to be done once for all your study areas
(if they all have the same OCS data source...)
    1. First check the GlobalVariables
    2. Run the 'ocsCombiClasses.py' script and connect each OCS
    combination of type to a GeoClimate one (open the file defined 
                                             in 'OCS_COMBINATION_STATISTICS')
    


@author: Jérémy Bernard, EDYTEM / Lab-STICC
"""
import glob
import os
import geopandas as gpd

import formatToGeoClimate as ftg
import download_data as dd
from utils import get_out_dir
from geoclimateCalculations import runGeoClimate
from GlobalVariables import OCS_ROOT_PATH, OCS_FOLDER_BASENAME, OCS_DATA_RELATIVE_PATH,\
    IGN_LID_VEG_CLASS_VAL, IGN_LID_BUILD_CLASS_VAL, LIDAR_ROOT_PATH, IGN_MNT_SRID,\
    IGN_LIDAR_PREFIX, IGN_MNT_SUFFIX, IGN_MNS_SUFFIX, IGN_MNT_EXT, IGN_MNS_EXT,\
    OCS_COMBINATION_CORRESPONDENCES, REPLACE_DEFINE_BUILD_TYPE, COMBI_DATA,\
    DATASETS, GRID_CELL_SIZE


# Define which combination is used
combination = {
    "building": {"height_roof": "input",
                 "type": "input"},
    "vegetation": {"all": "input"},
    "impervious": {"all": "input"},
    "water": {"all": "input"}}
# Output directory name
output_dir_name = "geoclimate"

# combination = {
#     "building": {"height_roof": "lidar",
#                  "type": "ocs undefined"},
#     "vegetation": {"all": "ocs+lidar"},
#     "impervious": {"all": "ocs"},
#     "water": {"all": "input"}}
# # Output directory name
# output_dir_name = "Full combi"

# Define the output SRID
srid_out = 2154


# Provider
lidar_provider = "IGN"

# OCS path for department 73
ocs_path = glob.glob(os.path.join(
    OCS_ROOT_PATH, 
    OCS_FOLDER_BASENAME.format("073"), 
    OCS_DATA_RELATIVE_PATH))[0]

# Run the case for a given study area
study_area_path = os.path.join(os.curdir, "Resources", "TestsData", "study_area.fgb")
input_path = os.path.join(os.curdir, "Resources", "TestsData", "geoclimate_osm")
build_path = os.path.join(input_path, "building.fgb")
veg_path = os.path.join(input_path, "vegetation.fgb")
imperv_path = os.path.join(input_path, "impervious.fgb")
water_path = os.path.join(input_path, "water.fgb")
road_path = os.path.join(input_path, "road.fgb")
rail_path = os.path.join(input_path, "rail.fgb")

# Output directory
output_dir = "/home/bernardj/Temp"

##############################################################################
# DEFINE VARIABLES THAT DEPENDS ON COUNTRY ###################################
##############################################################################
# Define the SRID of the MNT and MNS
srid_mnt = IGN_MNT_SRID

# Define which OCS vegetation and building classes should be used
lid_veg_class_val = IGN_LID_VEG_CLASS_VAL
lid_build_class_val = IGN_LID_BUILD_CLASS_VAL


##############################################################################
# 0. CREATE USEFUL BOOLEAN FROM DATA COMBINATIONS ###############################
##############################################################################
# LiDAR booleans
lidar_for_build = (combination["building"]["height_roof"] == "lidar")
lidar_for_veg =  (combination["vegetation"]["all"] == "lidar") or\
    (combination["vegetation"]["all"] == "ocs+lidar") or\
    (combination["vegetation"]["all"] == "input+lidar")
lidar_data_used = lidar_for_build or lidar_for_veg

# OCS booleans
ocs_for_build = (combination["building"]["type"] == "ocs all") or\
    (combination["building"]["type"] == "ocs undefined")
ocs_for_veg = (combination["vegetation"]["all"] == "ocs") or\
    (combination["vegetation"]["all"] == "ocs+lidar")
ocs_for_imperv = (combination["impervious"]["all"] == "ocs")
ocs_for_water = (combination["water"]["all"] == "ocs")
ocs_data_used = ocs_for_build or ocs_for_veg or ocs_for_imperv or ocs_for_water



# Get the study area file name
study_area_name = study_area_path.split(os.sep)[-1].split(".")[0]
study_area_out_path = os.path.join(output_dir, study_area_name)

##############################################################################
# 1. FIRST DOWNLOAD NEEDED DATA #################################################
##############################################################################
if lidar_data_used:
    # 1. DOWNLOAD THE LIDAR HD DATA
    # create the output dir if not exists
    if not os.path.exists(study_area_out_path):
        os.mkdir(study_area_out_path)
    
    # Download the LiDAR data
    dd.download_lidar(
        study_area_path = study_area_path,
        destination = LIDAR_ROOT_PATH
        )


###########################################################################
# 2. CREATE GEOCLIMATE LAYERS #############################################
###########################################################################
if lidar_data_used:
    # 1. CONVERT LIDAR DATA TO GEOCLIMATE LAYERS
    # Create the output directory if not exists
    lidar_output = get_out_dir(study_area_out_path, DATASETS["LIDAR"])
    if not os.path.exists(lidar_output):
        os.mkdir(lidar_output)
    lid_build_path, lid_veg_path = ftg.lidarToGeoclimate(
        build_path = build_path, 
        veg_path = veg_path, 
        study_area_name = study_area_name,
        study_area_path = study_area_path, 
        build_calc = lidar_for_build, 
        veg_calc = lidar_for_veg, 
        output_dir = output_dir, 
        provider = lidar_provider)


if ocs_data_used:
    # 2. CONVERT OCS DATA TO GEOCLIMATE LAYERS
    # Create the output directory if not exists
    ocs_output = get_out_dir(study_area_out_path, DATASETS["OCS"])
    if not os.path.exists(ocs_output):
        os.mkdir(ocs_output)
    if ocs_for_veg or ocs_for_imperv or ocs_for_water:
        # Convert OCS data to GeoClimate layers water, vegetation and impervious
        ocs_out_path =\
            ftg.ocsFrToGeoClimate(
                ocs_path = ocs_path,
                study_area_path = study_area_path,
                ocs_combi_correspondences = OCS_COMBINATION_CORRESPONDENCES,
                output_folder = ocs_output,
                layer_calc = {"vegetation": ocs_for_veg,
                              "impervious": ocs_for_imperv,
                              "water": ocs_for_water}
            )
    
    # Set the building type and use according to OCS data
    if ocs_for_build:
        if lidar_for_build:
            # Directly used the building file updated with LiDAR height
            build_for_ocs_path = lid_build_path
        else:
            build_for_ocs_path = build_path
        if combination["building"]["type"] == "ocs all":
            replace_defined = True
        if combination["building"]["type"] == "ocs undefined":
            replace_defined = False
        ocs_path_build = ftg.ocsBuildTypeUse(
            build_path = build_for_ocs_path,
            ocs_path = ocs_path,
            study_area_path = study_area_path,
            ocs_combi_correspondences = OCS_COMBINATION_CORRESPONDENCES,
            replace_defined = replace_defined,
            output_folder = ocs_output
            )


###########################################################################
# 2. BUILD THE NEEDED COMBINATION OF GEOCLIMATE LAYERS ####################
###########################################################################
# Create the output directory if not exists
combi_output = os.path.join(study_area_out_path, output_dir_name)
if not os.path.exists(combi_output):
    os.mkdir(combi_output)


# 1. Move the final building layer to the right directory
if ocs_for_build:
    final_build_path = ocs_path_build
else:
    final_build_path = build_path
gpd.read_file(final_build_path).to_crs(srid_out)\
    .to_file(os.path.join(combi_output, "building.fgb"))


# 2. Define the vegetation output
if lidar_for_veg:
    if ocs_for_veg:
        veg_to_combine = ocs_out_path["vegetation"]
    elif combination["vegetation"]["all"]!="lidar":
        veg_to_combine = veg_path
    final_veg_path = ftg.combine_veg(
            lid_veg_path = lid_veg_path,
            other_veg_path = veg_to_combine,
            srid_out = srid_out
            )
elif ocs_for_veg:
    final_veg_path = ocs_out_path["vegetation"]
else:
    final_veg_path = veg_path
gpd.read_file(final_veg_path).to_crs(srid_out)\
    .to_file(os.path.join(combi_output, "vegetation.fgb"))


# 3. Define the imperv output
if ocs_for_imperv:
    final_imperv_path = ocs_out_path["impervious"]
else:
    final_imperv_path = imperv_path
    # If the impervious data does not come from OCS, there is also the need
    # to include the route data in the output folder
    gpd.read_file(road_path).to_crs(srid_out)\
        .to_file(os.path.join(combi_output, "road.fgb"))
gpd.read_file(final_imperv_path).to_crs(srid_out)\
    .to_file(os.path.join(combi_output, "impervious.fgb"))
    

# 4. Define the water output
if ocs_for_water:
    final_water_path = ocs_out_path["water"]
else:
    final_water_path = water_path
gpd.read_file(final_water_path).to_crs(srid_out)\
    .to_file(os.path.join(combi_output, "water.fgb"))
    

###########################################################################
# 3. CALCULATE GEOCLIMATE INDICATORS AT GRID SCALE ########################
###########################################################################
# Create a grid based on the study area
gdf_study_area = gpd.read_file(study_area_path)
gdf_grid_split = gdf_study_area.make_grid(
    cell_size = GRID_CELL_SIZE
    )
# Keeps only cells located within the study area
gdf_grid_split = gdf_grid_split[gdf_grid_split.within(gdf_study_area.geometry[0])]
gdf_grid_split = gdf_grid_split.reset_index().rename({"index": "ID_GRID"}, axis = 1)
gdf_grid_split.to_file(os.path.join(combi_output, "grid.fgb"))

# Run GeoClimate using this grid and the newly created GeoClimate layers
gdf_out_grid = runGeoClimate(input_dir = combi_output)
gdf_out_grid.to_file(os.path.join(combi_output, "grid_indicators.fgb"))