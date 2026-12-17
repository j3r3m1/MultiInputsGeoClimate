#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Nov 20 16:14:58 2026

@author: bernardj
"""

import pandas as pd
from shapely.geometry import Polygon
import geopandas as gpd
import os
import glob

from utils import get_tile_id, get_out_dir, get_out_build_path,\
    get_out_veg_path, get_lidar_info
import download_data as dd
from GlobalVariables import TEMPORARY_DIRECTORY, QGIS_NODATA, DENSE_THRESH,\
    VEG_HEIGHT_PERC, VEG_HEIGHT_CLASS, OCS_ROOT_PATH, OCS_FOLDER_BASENAME, OCS_DATA_RELATIVE_PATH,\
        IGN_LID_VEG_CLASS_VAL, IGN_LID_BUILD_CLASS_VAL, LIDAR_ROOT_PATH, IGN_MNT_SRID,\
        IGN_LIDAR_PREFIX, IGN_MNT_SUFFIX, IGN_MNS_SUFFIX, IGN_MNT_EXT, IGN_MNS_EXT,\
        OCS_COMBINATION_CORRESPONDENCES, REPLACE_DEFINE_BUILD_TYPE, COMBI_DATA,\
        DATASETS

# Necessary imports if QGIS environment is used
from qgis.core import QgsApplication, QgsCoordinateReferenceSystem, QgsVectorLayer,\
    QgsRasterLayer

# # Starts the qgis application without the graphical user interface
gui_flag = False
app = QgsApplication([], gui_flag)
app.initQgis()

import processing
from processing.core.Processing import Processing
Processing.initialize()


def clipAllData(lidar_path, mns_path, mnt_path, build_path, study_area_path,
                srid_mnt):
    """Reduce the area of all input data to the area of interest (study area).


		Parameters
		_ _ _ _ _ _ _ _ _ _ 

            lidar_path: String
                Path where is saved the LIDAR points
            mns_path: String
                Path where is saved the LIDAR MNS
            mnt_path: String
                Path where is saved the LIDAR MNT
            build_path: String
                Path where are saved the buildings
            study_area_path: String
                Path where is saved the study area polygon
            srid_mnt: Int
                MNT EPSG code (will be also used for output building dataset)
    """
    # Define paths
    lidar_clip_path = os.path.join(TEMPORARY_DIRECTORY, "lidar_clip.las")
    mns_clip_path = os.path.join(TEMPORARY_DIRECTORY, "mns_clip.tif")
    mnt_clip_path = os.path.join(TEMPORARY_DIRECTORY, "mnt_clip.tif")
    build_clip_path = os.path.join(TEMPORARY_DIRECTORY, "build_clip.fgb")
    study_area_output_path = os.path.join(TEMPORARY_DIRECTORY, "study_area_output.fgb")
    
    # Crop MNS
    extent = cropRaster(
        raster_path = mns_path,
        srid_raster = srid_mnt, 
        raster_clip_path = mns_clip_path, 
        study_area_output_path = study_area_output_path,
        study_area_input_path = study_area_path
        )
    
    # Crop MNT
    extent_out = cropRaster(
        raster_path = mnt_path,
        srid_raster = srid_mnt, 
        raster_clip_path = mnt_clip_path, 
        study_area_output_path = study_area_output_path,
        extent = extent
        )
    
    # Crop LIDAR
    cropLidar(
        lidar_path = lidar_path,
        study_area_path = study_area_output_path,
        lidar_clip_path = lidar_clip_path
        )
    
    # Clip buildings
    gdf_build = gpd.read_file(build_path).to_crs(srid_mnt)
    gdf_build[gdf_build.intersects(gpd.read_file(study_area_output_path).geometry[0])]\
        .to_file(build_clip_path)
    
    return lidar_clip_path, mns_clip_path, mnt_clip_path, build_clip_path,\
        extent_out, study_area_output_path


def ocsFrToGeoClimate(ocs_path, study_area_path, ocs_combi_correspondences,
                         output_folder, layer_calc):
    """Creates and saves in GIS files all GeoClimate layers from the OCS 
    data except the building dataset. Note that the OCS built type 
    zones are removed.


		Parameters
		_ _ _ _ _ _ _ _ _ _ 

			ocs_path: String
				The path of the file containing the OCS data
           study_area_path: String
               The path of the file containing the study area geometry
           ocs_combi_correspondences: String
               The path of the file containing the correspondences
               between the OCS data and the GeoClimate input data
           output_folder: String
               Location where to save the output (input GeoClimate files)
           layer_calc: dictionary
               Dictionary containing as key the geoclimate layer name
               and as value a boolean indicating whether or not this
               layer should be calculated
    
		Returns
		_ _ _ _ _ _ _ _ _ _ 

            output_path_dict: dictionary
                Dictionary containing as key the geoclimate layer name
                and as value the corresponding path where is saved the
                layer file
    """
    gdf_study_area = gpd.read_file(study_area_path)
    gdf_ocs = gpd.read_file(ocs_path, mask = gdf_study_area).set_index("id")
    df_corres = pd.read_csv(ocs_combi_correspondences, header = 0, index_col = 0)
    
    gdf_dic = {}
    if layer_calc["impervious"]:
        gdf_dic["impervious"] = gpd.GeoDataFrame(columns = ["geometry", "type"])
    if layer_calc["water"]:
        gdf_dic["water"] = gpd.GeoDataFrame(columns = ["geometry", "type"])
    if layer_calc["vegetation"]:
        gdf_dic["vegetation"] = gpd.GeoDataFrame(columns = ["geometry", "type", "height_class"])
    # For each combination of OCS use and type
    for combi_i in df_corres.index:
        code_cs = df_corres.loc[combi_i, "code_cs"]
        code_us = df_corres.loc[combi_i, "code_us"]
        geoclimate_layer = df_corres.loc[combi_i, "geoclimate_layer"]
        # Convert only if the geometry is convertible to a GeoClimate input
        if geoclimate_layer in gdf_dic:
            # Filter the items in the data and fill GeoClimate input
            gdf_ocs_i = gdf_ocs[(gdf_ocs["code_cs"] == code_cs) *\
                                (gdf_ocs["code_us"] == code_us)]
            if not gdf_ocs_i.empty:
                geom_tmp = pd.concat([gdf_dic[geoclimate_layer]["geometry"], gdf_ocs_i["geometry"]])                    
                attrs_tmp = [pd.concat([gdf_dic[geoclimate_layer][c],
                                        pd.Series([df_corres.loc[combi_i, f"{geoclimate_layer}_{c}"] 
                                                   for i in gdf_ocs_i.index],
                                                  index = gdf_ocs_i.index,
                                                  name = c)])
                             for c in gdf_dic[geoclimate_layer].drop("geometry", axis = 1).columns]
                gdf_dic[geoclimate_layer] = gpd.GeoDataFrame(pd.concat(attrs_tmp + [geom_tmp], axis = 1))
    
    # Save the resulting GeoClimate inputs
    output_path_dict = {}
    for layer, gdf_l in gdf_dic.items():
        if not gdf_l.empty:
            output_path_dict[layer] = os.path.join(output_folder, layer + ".fgb")
            gdf_l.to_file(output_path_dict[layer])
            
    if not layer_calc["impervious"]:
        gdf_dic["impervious"] = None
    if not layer_calc["water"]:
        gdf_dic["water"] = None
    if not layer_calc["vegetation"]:
        gdf_dic["vegetation"] = None
    
    return output_path_dict
    
        
def ocsBuildTypeUse(build_path, ocs_path, study_area_path, 
                    ocs_combi_correspondences, output_folder, 
                    replace_defined = True):
    """Update the type and use of a building dataset using the OCS data.

		Parameters
		_ _ _ _ _ _ _ _ _ _ 

			build_path: String
				The path of the file containing the building data
			ocs_path: String
				The path of the file containing the OCS data
           study_area_path: String
               The path of the file containing the study area geometry
           ocs_combi_correspondences: String
               The path of the file containing the correspondences
               between the OCS data and the GeoClimate input data
           output_folder: String
               Location where to save the output (input GeoClimate files)
           replace_defined: boolean, default True
               If False, only buildings having undefined type and use
               are updated. Else, all buildings having an OCS types
               are updated
    
		Returns
		_ _ _ _ _ _ _ _ _ _ 

            None
    """    
    gdf_study_area = gpd.read_file(study_area_path)
    gdf_ocs = gpd.read_file(ocs_path, mask = gdf_study_area).set_index("id")
    df_corres = pd.read_csv(ocs_combi_correspondences, header = 0, index_col = 0)
    gdf_build = gpd.read_file(build_path).to_crs(gdf_ocs.crs)
    
    # Filters input buildings having no defined types 
    if replace_defined:
        gdf_build_2change = gdf_build.copy(deep = True)
    else:
        gdf_build_2change = gdf_build[(gdf_build["TYPE"] == "undefined") *
                                      (gdf_build["MAIN_USE"] == "undefined")]
    gdf_build_unchged = gdf_build.reindex(gdf_build.index.difference(gdf_build_2change.index))
    
    # Filter OCS data only for combinations implying the GeoClimate building layer
    df_corres = df_corres[df_corres["geoclimate_layer"] == "building"]
    gdf_ocs_build = gdf_ocs[gdf_ocs[["code_cs", "code_us"]]\
        .isin(df_corres[["code_cs", "code_us"]].to_dict(orient = "list"))\
            .sum(axis = 1) == 2]
    
    # Identify buildings included in an OCS building area and join OCS attributes
    gdf_build_inters = gpd.sjoin(
        left_df=gpd.GeoDataFrame({"geometry":gdf_build_2change.representative_point()}), 
        right_df=gdf_ocs_build[["geometry"]], 
        how="left", 
        predicate="intersects"
        )
    gdf_build_inters = gdf_build_2change.join(gdf_build_inters["id"]).join(gdf_ocs_build[["code_cs", "code_us"]],
                                             on = "id")[["code_cs", "code_us"]].dropna()
    
    if not gdf_build_inters.empty:
        # Identify all the combinations of OCS and US in the data
        combi = gdf_build_inters.groupby(gdf_build_inters.columns.to_list()).count().index
        for cs_i, us_i in combi:
            # Filter the items in the data and change their type according to OCS
            idx_i = gdf_build_inters[(gdf_build_inters["code_cs"] == cs_i) *\
                                     (gdf_build_inters["code_us"] == us_i)].index
            gdf_build_inters.loc[idx_i, "TYPE"] =\
                df_corres[(df_corres["code_cs"] == cs_i) *\
                          (df_corres["code_us"] == us_i)]["building_type"].values[0]
            gdf_build_inters.loc[idx_i, "MAIN_USE"] =\
                df_corres[(df_corres["code_cs"] == cs_i) *\
                          (df_corres["code_us"] == us_i)]["building_use"].values[0]
        
        # Modify the source data for the buildings where we have OCS info
        idx_chg = gdf_build_inters.index
        gdf_build_2change.loc[idx_chg, ["TYPE", "MAIN_USE"]] = \
            gdf_build_inters.loc[idx_chg, ["TYPE", "MAIN_USE"]].values
        
    # Merge with the unchanged buildings and save the resulting data
    build_path = os.path.join(output_folder, "building.fgb")
    pd.concat([gdf_build_2change, gdf_build_unchged])\
        .to_file(build_path)
        
    return build_path
            
            
def lidarToGeoclimate(build_path, veg_path, study_area_name, study_area_path,
                      build_calc, veg_calc, output_dir, provider):
    """Convert the LiDAR data into building and / or vegetation GeoClimate data.
    Note that a vegetation input is needed if you want to accurately 
    calculate the building height...


		Parameters
		_ _ _ _ _ _ _ _ _ _ 

            build_path: String
                Path where are saved the buildings (with all needed
                                                    GeoClimate building
                                                    table attributes except
                                                    height_roof and height_wall)
            veg_path: String
                Path where is saved the vegetation (with height_class attribute)
            lidar_root_path: String
                Path where is saved the LiDAR data for the current study area
            study_area_name: String
                Study area name
            study_area_path: String
                Path where is saved the study area polygon
            build_calc: String
                Whether or not the LiDAR data should be used for 
                determining building height
            build_calc: String
                Whether or not the LiDAR data should be used for 
                creating the vegetation data
            output_dir: String
                Root directory where to save the outputs
            provider: String
                Provider name used to get useful informations such as
                SRID or LiDAR conversion dictionaries
    
		Returns
		_ _ _ _ _ _ _ _ _ _ 

            build_path: String
                Path of the file where are saved the updated buildings
                (or the input buildings if build_calc is False)
            veg_path: String
                Path of the file where is saved the updated vegetation
                (or the input vegetation if veg_calc is False)
    """
    # Get useful informations
    lidar_output = get_out_dir(os.path.join(output_dir, study_area_name), DATASETS["LIDAR"])
    lidar_build = get_out_build_path(os.path.join(output_dir, study_area_name), DATASETS["LIDAR"])
    lidar_veg = get_out_veg_path(os.path.join(output_dir, study_area_name), dataset = DATASETS["LIDAR"])
    lidar_root_path = dd.get_lidar_dir(root_dir = LIDAR_ROOT_PATH, study_area = study_area_name)
    srid_mnt, lid_build_class_val, lid_veg_class_val = \
        get_lidar_info(provider = provider)
    
    if (not os.path.exists(lidar_build) and build_calc) or\
        (not os.path.exists(lidar_veg) and veg_calc):
        # For each tile, create the needed dataset
        list_lidar_files = glob.glob(os.path.join(lidar_root_path, "Points", "*"))
        for i, f in enumerate(list_lidar_files):
            # Get file names and corresponding tile id
            f_name = f.split(os.sep)[-1].split(".")[0]
            tile_id = get_tile_id(
                file_name = f_name,
                provider = "IGN"
                )
            
            print(f"Process tile 'tile_id' ({i+1}/{len(list_lidar_files)})")
            
            # Define the output file paths
            output_veg_path = os.path.join(lidar_output, f"vegetation_{tile_id}.fgb")
            output_build_path = os.path.join(lidar_output, f"buildings_{tile_id}.fgb")
            
            # Define the output folder for LiDAR data
            lidar_path = f
            mnt_path = os.path.join(lidar_root_path, "MNT", f"{IGN_LIDAR_PREFIX}{tile_id}{IGN_MNT_SUFFIX}{IGN_MNT_EXT}")
            mns_path = os.path.join(lidar_root_path, "MNS", f"{IGN_LIDAR_PREFIX}{tile_id}{IGN_MNS_SUFFIX}{IGN_MNS_EXT}")
            
            if ((not os.path.exists(output_veg_path)) or (not os.path.exists(output_build_path))):
                # 2. PRE-PROCESS THE DATA
                # Crop LIDAR
                lidar_clip_path, mns_clip_path, mnt_clip_path, build_clip_path, study_area_clip_path,\
                    extent = \
                        clipAllData(
                            lidar_path = lidar_path,
                            mns_path =  mns_path,
                            mnt_path = mnt_path,
                            build_path = build_path, 
                            study_area_path = study_area_path,
                            srid_mnt = srid_mnt
                            )
                # Calculate height difference between the MNT and the MNS
                surface_height_path = \
                    elementHeigh(
                        mns_path = mns_clip_path, 
                        mnt_path = mnt_clip_path
                        )
                
                if veg_calc:
                    # 3. CONVERT LIDAR DATA TO VEGETATION
                    if not os.path.exists(output_veg_path):
                        lidarToVegetation(
                            lidar_path = lidar_clip_path,
                            surface_height_path = surface_height_path,
                            lid_veg_class_val = lid_veg_class_val,
                            lid_build_class_val = lid_build_class_val, 
                            extent = extent,
                            output_folder = lidar_output,
                            out_veg_path = output_veg_path)
                    veg_path = output_veg_path
                
                if (build_calc and not os.path.exists(output_build_path)):
                    # 4. CONVERT LIDAR DATA TO BUILDING HEIGHT
                    lidarToBuildings(
                        surface_height_path = surface_height_path,
                        build_path = build_clip_path,
                        veg_path = veg_path,
                        output_folder = lidar_output,
                        out_build_path = output_build_path)
            
    # Gather buildings and vegetation in a single file
    if build_calc:
        list_build_files = glob.glob(os.path.join(lidar_output, "buildings_*"))
        gdf_build = pd.concat([gpd.read_file(bf) for bf in list_build_files]).set_index("ID_BUILD")
        # Set the minimum building height to 3 m
        gdf_build.loc[gdf_build[gdf_build["HEIGHT_ROOF"] < 3].index,"HEIGHT_ROOF"] = 3
        gdf_build.loc[gdf_build[gdf_build["HEIGHT_ROOF"] < 3].index,"HEIGHT_WALL"] = 3
        gdf_build.to_file(lidar_build)
        build_path = lidar_build
    if veg_calc:
        list_veg_files = glob.glob(os.path.join(lidar_output, "vegetation_*"))
        pd.concat([gpd.read_file(bf) for bf in list_veg_files])\
            .to_file(lidar_veg)
        veg_path = lidar_veg

    return build_path, veg_path


def lidarToBuildings(surface_height_path, build_path, veg_path, output_folder,
                     out_build_path):
    """Creates and saves in a GIS file the GeoClimate building layer from:
        - the LIDAR MNS-MNT difference
        - a building footprint geometry source with all attributes
        needed in the GeoClimate building table except height_wall and
        height_roof


		Parameters
		_ _ _ _ _ _ _ _ _ _ 

            surface_height_path: String
                Path where is saved the element height
            build_path: String
                Path where are saved the buildings (with all needed
                                                    GeoClimate building
                                                    table attributes except
                                                    height_roof and height_wall)
            veg_path: String
                Path where is saved the vegetation (with height_class attribute)
            output_folder: String
                Location where to save the output (building input GeoClimate file)
    
		Returns
		_ _ _ _ _ _ _ _ _ _ 

            None
    """
    # Define paths
    surface_height_path = os.path.join(TEMPORARY_DIRECTORY, "surface_height.tif")
    build_buff_path = os.path.join(TEMPORARY_DIRECTORY, "build_buff.fgb")
    build_buff_noveg_path = os.path.join(TEMPORARY_DIRECTORY, "build_buff_noveg.fgb")
    
   
    # Get the raster resolution
    surface_height = QgsRasterLayer(surface_height_path, "raster")
    raster_res = (
                surface_height.extent().xMaximum()
                - surface_height.extent().xMinimum()
            ) / surface_height.width()
    
    
    # Calculate a negative buffer on the buildings to be sure to have superimposition
    # between building footprints and surface height pixels
    gdf_build_clip = gpd.read_file(build_path)
    gdf_build_buff = gdf_build_clip.copy(deep = True)
    gdf_build_buff.geometry = gdf_build_buff.buffer(-raster_res, quad_segs = 1)
    not_empty_idx = gdf_build_buff.index.difference(gdf_build_buff[gdf_build_buff.is_empty].index)
    gdf_build_buff = gdf_build_buff.reindex(not_empty_idx)
    gdf_build_buff.geometry = gdf_build_buff.make_valid()
    gdf_build_buff.to_file(build_buff_path)
    
    # Remove building areas that are covered by high vegetation
    processing.run("native:multidifference", 
                   {'INPUT':build_buff_path,
                    'OVERLAYS':[veg_path],
                    'OUTPUT':build_buff_noveg_path})
    
    # Calculate the minimum and maximum height value for each buffered building 
    processing.run("grass:v.rast.stats", 
                   {'map':build_buff_noveg_path,
                    'raster':surface_height_path,
                    'column_prefix':'height',
                    'method':[9,11],'percentile':90,
                    'output':out_build_path,
                    'GRASS_REGION_PARAMETER':None,
                    'GRASS_REGION_CELLSIZE_PARAMETER':0,
                    'GRASS_SNAP_TOLERANCE_PARAMETER':-1,
                    'GRASS_MIN_AREA_PARAMETER':1e-04,
                    'GRASS_OUTPUT_TYPE_PARAMETER':0,
                    'GRASS_VECTOR_DSCO':'','GRASS_VECTOR_LCO':'',
                    'GRASS_VECTOR_EXPORT_NOCAT':False})
    
    # Join the minimum height to height_wall, maximum to height_roof and save file
    gdf_output_build = gpd.read_file(out_build_path).set_index("ID_BUILD")
    gdf_build_clip = gdf_build_clip.join(gdf_output_build[["height_first_quartile",
                                                           "height_third_quartile"]], 
                                         on = "ID_BUILD")
    
    if gdf_build_clip.columns.str.lower().isin(["height_roof"]).sum() > 0:
        gdf_build_clip.drop("HEIGHT_ROOF", axis = 1, inplace = True)
    if gdf_build_clip.columns.str.lower().isin(["height_wall"]).sum() > 0:
        gdf_build_clip.drop("HEIGHT_WALL", axis = 1, inplace = True)
    gdf_build_clip.rename({"height_first_quartile": "HEIGHT_WALL",
                           "height_third_quartile": "HEIGHT_ROOF"}, 
                          axis = 1).to_file(out_build_path)
    
    
def lidarToVegetation(lidar_path, surface_height_path, lid_veg_class_val,
                      lid_build_class_val, extent, output_folder, out_veg_path):
    """Creates and saves in GIS files the GeoClimate vegetation layer from:
        - the LIDAR points,
        - the LIDAR MNS,
        - the LIDAR MNT


		Parameters
		_ _ _ _ _ _ _ _ _ _ 

            lidar_path: String
                Path where is saved the LIDAR points
            surface_height_path: String
                Path where is saved the surface elevation height (MNS-MNT)
            lid_veg_class_val: List
                List of LIDAR point values for vegetation
            lid_build_class_val: List
                List of LIDAR point values for buildings
            extent: QGIS extent
                Extent of the MNS and MNT data for the study area
            output_folder: String
                Location where to save the output (veg input GeoClimate file)
            out_veg_path: String
                Path of the output vegetation path
            
    
		Returns
		_ _ _ _ _ _ _ _ _ _ 

            None
    """
    # DEFINE PATHS
    lidar_build_d = os.path.join(TEMPORARY_DIRECTORY, "lidar_build.tif")
    lidar_veg_d = os.path.join(TEMPORARY_DIRECTORY, "lidar_veg.tif")
    lidar_all_d = os.path.join(TEMPORARY_DIRECTORY, "lidar_all.tif")
    lidar_veg_pix = os.path.join(TEMPORARY_DIRECTORY, "lidar_veg_pix.tif")
    lidar_veg_pix_all = os.path.join(TEMPORARY_DIRECTORY, "lidar_veg_pix_all.tif")
    veg_height = os.path.join(TEMPORARY_DIRECTORY, "veg_height.tif")
    polygon_veg = os.path.join(TEMPORARY_DIRECTORY, "polygon_veg.fgb")
    polygon_veg_height = os.path.join(TEMPORARY_DIRECTORY, "polygon_veg_height.fgb")
    unvalidated_veg = os.path.join(TEMPORARY_DIRECTORY, "unvalidated_veg.fgb")
    
    
    
    # GET FILE NAMES FOR SOME RASTER DATA OPERATIONS
    veg_points = os.path.basename(lidar_veg_d).split(".")[0]
    build_points = os.path.basename(lidar_build_d).split(".")[0]
    all_points = os.path.basename(lidar_all_d).split(".")[0]
    veg_pix = os.path.basename(lidar_veg_pix_all).split(".")[0]
    surf_h_pix = os.path.basename(surface_height_path).split(".")[0]
    
    
    # Get the raster resolution
    surface_height = QgsRasterLayer(surface_height_path, "raster")
    raster_res = (
                surface_height.extent().xMaximum()
                - surface_height.extent().xMinimum()
            ) / surface_height.width()
    
    
    # 1. CREATE DENSITY OF POINT RASTER MAPS    
    # LIDAR building classe filtering and calculate the density of these points
    processing.run("pdal:density",
                   {'INPUT':lidar_path,'RESOLUTION':raster_res,'TILE_SIZE':1000,
                    'FILTER_EXPRESSION':f'Classification = {" OR Classification = ".join(lid_build_class_val)}',
                    'FILTER_EXTENT': extent,'ORIGIN_X':None,'ORIGIN_Y':None,'OUTPUT':lidar_build_d})

    # LIDAR vegetation classes filtering (medium and high) and calculate the density of these points
    processing.run("pdal:density", {'INPUT':lidar_path,'RESOLUTION':raster_res,'TILE_SIZE':1000,
                                    'FILTER_EXPRESSION':f'Classification = {" OR Classification = ".join(lid_veg_class_val)}',
                                    'FILTER_EXTENT': extent,'ORIGIN_X':None,'ORIGIN_Y':None,'OUTPUT':lidar_veg_d})
    # Calculate the density of all points
    processing.run("pdal:density", {'INPUT':lidar_path,'RESOLUTION':raster_res,'TILE_SIZE':1000, 'FILTER_EXPRESSION':'',
                                    'FILTER_EXTENT':extent, 'ORIGIN_X':None,'ORIGIN_Y':None,'OUTPUT':lidar_all_d})
    


    # 2. IDENTIFY PIXELS HAVING VEGETATION AND CONVERT TO VECTOR
    # Selection of pixels having mainly vegetation
    processing.run("native:rastercalc", 
                   {'LAYERS':[lidar_veg_d, lidar_all_d, lidar_build_d],
                    'EXPRESSION':f'("{veg_points}@1" > "{build_points}@1") * (("{veg_points}@1" / "{all_points}@1") > {DENSE_THRESH})',
                    'EXTENT':None,'CELL_SIZE':None,'CRS':None,'OUTPUT':lidar_veg_pix})
    
    # Classify the vegetation into three classes: low, medium and high veg
    input_layer_name = lidar_veg_pix.split(os.sep)[-1].split(".")[0]
    classif_formulae = f"""if("{input_layer_name}@1"*"{surf_h_pix}@1"<{VEG_HEIGHT_CLASS["low"]},
        0,if( "{input_layer_name}@1"*"{surf_h_pix}@1"<{VEG_HEIGHT_CLASS["medium"]}, 1,2))"""
    veg_classes = processing.run("native:rastercalc",
                   {'LAYERS':[lidar_veg_pix, surface_height_path],
                    'EXPRESSION':classif_formulae,
                    'EXTENT':None,'CELL_SIZE':None,
                    'CRS':None,'CREATION_OPTIONS':None,
                    'OUTPUT':'TEMPORARY_OUTPUT'})["OUTPUT"]
    
    # Convert raster to vector and filter vegetation polygons
    polygon_veg = processing.run("gdal:polygonize", 
                   {'INPUT':veg_classes,
                    'BAND':1,'FIELD':'DN','EIGHT_CONNECTEDNESS':True,
                    'EXTRA':'','OUTPUT':'TEMPORARY_OUTPUT'})["OUTPUT"]
    # Buffer and union vegetation geometries to remove isolated points
    gdf_veg = gpd.read_file(polygon_veg)
    gpd.GeoSeries(gdf_veg[gdf_veg["DN"] != 0].buffer(
        raster_res,
        quad_segs = 1).simplify(
            tolerance = raster_res, 
            preserve_topology=True).union_all(),
                  crs = f"EPSG:{surface_height.crs().postgisSrid()}").explode()\
        .to_file(polygon_veg)
    
    
    
    # 2. CALCULATE VEGETATION HEIGHT AND ADD AS ATTRIBUTE TO EACH VEG GEOMETRY
    # Set null values to 0 (no vegetation)
    processing.run("grass:r.null", 
                   {'map':lidar_veg_pix,'setnull':QGIS_NODATA,'null':0,'-f':False,
                    '-i':False,'-n':False,'-c':False,'-r':False,'output':lidar_veg_pix_all,
                    'GRASS_REGION_PARAMETER':None,'GRASS_REGION_CELLSIZE_PARAMETER':0,
                    'GRASS_RASTER_FORMAT_OPT':'','GRASS_RASTER_FORMAT_META':''})

    processing.run("native:rastercalc", 
                   {'LAYERS':[surface_height_path, lidar_veg_pix_all],
                    'EXPRESSION':f'if("{veg_pix}@1" = 1,"{surf_h_pix}@1",0)',
                    'EXTENT':extent,'CELL_SIZE':None,'CRS':None,'OUTPUT':veg_height})
    
    # Calculate a height percentile of each vegetation geometry
    processing.run("grass:v.rast.stats", 
                   {'map':polygon_veg,
                    'raster':veg_height,
                    'column_prefix':'height','method':[12],
                    'percentile': VEG_HEIGHT_PERC * 100,
                    'output':polygon_veg_height,
                    'GRASS_REGION_PARAMETER':None,
                    'GRASS_REGION_CELLSIZE_PARAMETER':0,
                    'GRASS_SNAP_TOLERANCE_PARAMETER':-1,
                    'GRASS_MIN_AREA_PARAMETER':1e-04,
                    'GRASS_OUTPUT_TYPE_PARAMETER':0,
                    'GRASS_VECTOR_DSCO':'','GRASS_VECTOR_LCO':'',
                    'GRASS_VECTOR_EXPORT_NOCAT':False})
    
    
    # Convert the vegetation height to a GeoClimate height_class
    gdf_veg = gpd.read_file(polygon_veg_height)
    high_veg_idx = gdf_veg[gdf_veg["height_percentile_90"] > VEG_HEIGHT_CLASS["low"]].index
    low_veg_idx = gdf_veg.index.difference(high_veg_idx)
    gdf_veg.loc[high_veg_idx, "height_class"] = "high"
    gdf_veg.loc[low_veg_idx, "height_class"] = "low"
    gdf_veg.drop(["height_percentile_90", "cat"], axis = 1, inplace = True)
    gdf_veg.to_file(unvalidated_veg)
    
    # Make the vegetation geometries valid
    processing.run("native:fixgeometries",
                   {'INPUT':unvalidated_veg,
                    'METHOD':1,'OUTPUT':out_veg_path})
    
    

def getBuildingsExtent(build_path, srid_out, study_area_path):
    """Get the building extent in the right SRID and save to a file


		Parameters
		_ _ _ _ _ _ _ _ _ _ 
            
            build_path: String
                Path where are saved the buildings
            srid_out: Int
                Output SRID code
            study_area_path: String
                Path where is saved the study area polygon
    
		Returns
		_ _ _ _ _ _ _ _ _ _ 

            None
    """
    # Create a polygon for the study area based on building extent
    build_vec = QgsVectorLayer(build_path, "vector")
    build_bbox = build_vec.extent()
    srid = build_vec.crs().postgisSrid()
    lon_point_list = [build_bbox.xMinimum(), build_bbox.xMaximum(), build_bbox.xMaximum(), build_bbox.xMinimum(), build_bbox.xMinimum()]
    lat_point_list = [build_bbox.yMinimum(), build_bbox.yMinimum(), build_bbox.yMaximum(), build_bbox.yMaximum(), build_bbox.yMinimum()]
    polygon_geom = Polygon(zip(lon_point_list, lat_point_list))
    gpd.GeoDataFrame(index=[0], crs=f'epsg:{srid}',
                     geometry=[polygon_geom]).to_crs(srid_out).to_file(filename=study_area_path)
    

    
def cropRaster(raster_path, srid_raster, raster_clip_path, 
               study_area_output_path, study_area_input_path = None,
               extent = None):
    """Crop a raster based on a polygon geometry ('study_area_input_path')
    or an extent


		Parameters
		_ _ _ _ _ _ _ _ _ _ 

            raster_path: String
                Path where is saved the input raster data
            srid_raster: Int
                The SRID of the input raster 
            raster_clip_path: String
                Path where is saved the clipped (output) raster data
            study_area_output_path: String
                Path where is saved the study area polygon
            study_area_input_path: String
                Path where is saved the study area polygon
            extent: String
                QGIS extent used to crop the data
    
		Returns
		_ _ _ _ _ _ _ _ _ _ 

            None
    """
    if not study_area_input_path and not extent:
        raise print("Either 'study_area_input_path' OR 'extent' should be passed as inputs")
    
    else:
        if study_area_input_path:
            # Crop the MNS based on an input geometry
            processing.run("gdal:cliprasterbymasklayer",
                           {'INPUT':raster_path,'MASK':study_area_input_path,
                            'SOURCE_CRS':QgsCoordinateReferenceSystem(f'EPSG:{srid_raster}'),
                            'TARGET_CRS':QgsCoordinateReferenceSystem(f'EPSG:{srid_raster}'),
                            'TARGET_EXTENT':None, 'NODATA':QGIS_NODATA, 
                            'ALPHA_BAND':False,'CROP_TO_CUTLINE':False,
                            'KEEP_RESOLUTION':False,'SET_RESOLUTION':False,
                            'X_RESOLUTION':None,'Y_RESOLUTION':None,
                            'MULTITHREADING':False,'OPTIONS':None,
                            'DATA_TYPE':0,'EXTRA':'','OUTPUT':raster_clip_path})
        
        elif extent:
            processing.run("gdal:cliprasterbyextent", 
                           {'INPUT':raster_path,'PROJWIN':extent,
                            'OVERCRS':False,'NODATA':None,'OPTIONS':None,
                            'DATA_TYPE':0,'EXTRA':'','OUTPUT':raster_clip_path})
            
        
        # Create an updated polygon for the study area based on raster extent
        raster_bbox = QgsRasterLayer(raster_clip_path, "raster").extent()
        lon_point_list = [raster_bbox.xMinimum(), raster_bbox.xMaximum(), raster_bbox.xMaximum(), raster_bbox.xMinimum(), raster_bbox.xMinimum()]
        lat_point_list = [raster_bbox.yMinimum(), raster_bbox.yMinimum(), raster_bbox.yMaximum(), raster_bbox.yMaximum(), raster_bbox.yMinimum()]
        polygon_geom = Polygon(zip(lon_point_list, lat_point_list))
        gdf_bbox = gpd.GeoDataFrame(index=[0], crs=f'epsg:{srid_raster}', geometry=[polygon_geom])
        gdf_bbox.to_file(filename=study_area_output_path)
        
        # Calculate an extent of the study area raster
        filter_extent = f'{raster_bbox.xMinimum()},{raster_bbox.xMaximum()},{raster_bbox.yMinimum()},{raster_bbox.yMaximum()} [EPSG:{srid_raster}]'
        print(filter_extent)
        return filter_extent


def cropLidar(lidar_path, study_area_path, lidar_clip_path):
    """Crop LIDAR data based on a filter extent


		Parameters
		_ _ _ _ _ _ _ _ _ _ 

            lidar_path: String
                Path where is saved the LIDAR points
            study_area_path: String
                Path where is saved the study area polygon
            lidar_clip_path: String
                Path where will be saved the lidar clip path
    
		Returns
		_ _ _ _ _ _ _ _ _ _ 

            None
    """    
    # Reduce the size of the area of calculation for Lidar data except that the MNS bbox is used (instead of the study area one) in order to have exactly the same locations for raster pixels
    processing.run("pdal:clip", {'INPUT':lidar_path,'OVERLAY':study_area_path,
                                 'FILTER_EXPRESSION':'','FILTER_EXTENT':None,
                                 'OUTPUT':lidar_clip_path})



def elementHeigh(mns_path, mnt_path):
    """Calculate height difference between the MNT and the MNS


		Parameters
		_ _ _ _ _ _ _ _ _ _ 

            mnt_path: String
                Path where is saved the LIDAR MNT
            mns_path: String
                Path where is saved the LIDAR MNS    
            surface_height_path: String
                Path where is saved the element height 
    
		Returns
		_ _ _ _ _ _ _ _ _ _ 

            surface_height_path: String
                Path where is saved the MNS-MNT raster difference
    """
    # Define Path
    surface_height_path = os.path.join(TEMPORARY_DIRECTORY, "surface_height.tif")
    
    processing.run("gdal:rastercalculator", 
                   {'INPUT_A':mns_path,'BAND_A':1,
                    'INPUT_B':mnt_path,'BAND_B':1,
                    'INPUT_C':None,'BAND_C':None,'INPUT_D':None,
                    'BAND_D':None,'INPUT_E':None,'BAND_E':None,
                    'INPUT_F':None,'BAND_F':None,'FORMULA':'A-B',
                    'NO_DATA':QGIS_NODATA,'EXTENT_OPT':0,
                    'PROJWIN':None,'RTYPE':5,'CREATION_OPTIONS':None,
                    'EXTRA':'','OUTPUT':surface_height_path})
    
    return surface_height_path

def combine_veg(lid_veg_path, other_veg_path, srid_out):
    """Combine two sources of vegetation


		Parameters
		_ _ _ _ _ _ _ _ _ _ 

            lid_veg_path: String
                Path where is saved the vegetation created from LIDAR data
            other_veg_path: String
                Path where is saved the vegetation created with an other
                source than LiDAR
            srid_out: int
                SRID that should be used for the output data
    
		Returns
		_ _ _ _ _ _ _ _ _ _ 

            combined_veg_path: String
                Path where is saved the combined vegetation data
    """
    combined_veg_path = os.path.join(TEMPORARY_DIRECTORY, "combined_veg.fgb")
    gdf_veg = pd.concat([gpd.read_file(lid_veg_path).to_crs(srid_out),
                         gpd.read_file(other_veg_path).to_crs(srid_out)])
    gdf_veg.to_file(combined_veg_path)
    
    return combined_veg_path