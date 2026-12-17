#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Thu Dec 10 11:33:53 2026

@author: bernardj
"""

import os
import shutil
import glob
import geopandas as gpd
import pandas as pd
import subprocess

from GlobalVariables import TEMPORARY_DIRECTORY


def runGeoClimate(input_dir):
    """Create and execute the GeoClimate command calculations (using subgrids if needed)

		Parameters
		_ _ _ _ _ _ _ _ _ _ 

			city_list: List
				List of cities
           
		Returns
		_ _ _ _ _ _ _ _ _ _ 

           grid_output_folder: The directory of the folder containing the geoclimate
           results of each subgrid
    """
    # Get the list of layers (files) located in the input directory
    list_layers = glob.glob(os.path.join(input_dir, "*"))
    dict_layers = {path.split(os.sep)[-1].split(".")[0] : path for path in list_layers}

    # Creates a XxX m regular grid
    gdf_grid = gpd.read_file(dict_layers["grid"])
    gdf_grid_split = gdf_grid.make_grid(
        cell_size = 15000
        )
    
    # Delete grid output folder content
    grid_output_folder = os.path.join(TEMPORARY_DIRECTORY, "Outputs")
    if os.path.exists(grid_output_folder):
        if len(os.listdir(grid_output_folder)) > 0:
            list_out_files = glob.glob(os.path.join(grid_output_folder, "*"))
            for f in list_out_files:
                if os.path.isdir(f):
                    shutil.rmtree(f)
                else:
                    os.remove(f)
    else:
        os.mkdir(grid_output_folder)
        
    
    # For each subzone of the study area, calculate the GeoClimate indicators
    for i, geom in enumerate(gdf_grid_split.geometry):
        print(f"Subgrid {i+1}/{gdf_grid_split.index.size}")
        # Create a temporary folder for each subgrid
        subgrid_dir = os.path.join(grid_output_folder, str(i))
        os.mkdir(subgrid_dir)
        
        # Define temporary file names
        gridfilename = os.path.join(subgrid_dir, "grid.fgb")
        layfilename = os.path.join(subgrid_dir, "{0}.fgb")
        grid_output_path = os.path.join(grid_output_folder, f"grid_out_tmp_{i}.fgb")
        
        # Reduce data size and save in temporary files
        gdf_grid[gdf_grid.centroid.intersects(geom)].to_file(gridfilename)
        for lay in dict_layers:
            if lay != "grid":
                gdf_lay = gpd.read_file(dict_layers[lay])
                gdf_lay[gdf_lay.intersects(geom)].to_file(layfilename.format(lay))
        
        groovy_cmd = f"""groovy {os.path.join(os.path.dirname(os.path.realpath(__file__)), "calculateUCP.groovy")} 
        {subgrid_dir} {grid_output_path}
        {TEMPORARY_DIRECTORY}"""
        
        # Execute the GeoClimate workflow and log informations
        try:
            for line in runProcess(groovy_cmd.split()):
                print(line.decode("utf8"))
        except:
            raise Exception("Groovy script was not run")
    
    gdf_indic = pd.concat([gpd.read_file(f) for f in glob.glob(os.path.join(grid_output_folder, "grid_out_tmp*"))])
    return gdf_indic


def runProcess(exe):
    """Function to run subprocesses using shell and getting live log.

		Parameters
		_ _ _ _ _ _ _ _ _ _ 

			exe: list
				List of key words composing the execution command (e.g. ['echo', 'Hello world'])
        
    Source of the code: https://stackoverflow.com/questions/4760215/running-shell-command-and-capturing-the-output    
    """
    
    p = subprocess.Popen(exe, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    while(True):
        # returns None while subprocess is running
        retcode = p.poll() 
        line = p.stdout.readline()
        yield line
        if retcode is not None:
            break