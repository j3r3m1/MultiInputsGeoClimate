# -*- coding: utf-8 -*-
"""
Download useful data using the IGN API and some QGIS plugins

# Jérémy Bernard, EDYTEM / Lab-STICC
"""

import sys
import os
from qgis.core import QgsApplication, Qgis

from utils import get_home_plugin_path

# # Starts the qgis application without the graphical user interface
gui_flag = False
app = QgsApplication([], gui_flag)
app.initQgis()



def download_lidar(study_area_path, destination, download_points = True, 
                   download_mnt = True, download_mns = True):
    """Download the LiDAR points, MNT and MNS data from the IGN API
    using the 'PointCloudFR' QGIS plugin for the zone covered by
    the geometries in the 'study_area_path' file.


		Parameters
		_ _ _ _ _ _ _ _ _ _ 

            study_area_path: String
                Path of the vector file containing the zone to download
            destination: String
                Path of the folder where the data is downloaded
            download_points: boolean, default True
                Whether the LiDAR points should be downloaded
            download_mnt: boolean, default True
                Whether the LiDAR MNT should be downloaded
            download_mns: boolean, default True
                Whether the LiDAR MNS should be downloaded
    """
    import processing

    from processing.core.Processing import Processing
    Processing.initialize()

    # Add the QGIS plugin directory to the Python paths
    HOME_PLUGIN_PATH = get_home_plugin_path(
        qgis_version = int(Qgis.QGIS_VERSION.split('.')[0]),
        profile_name=None)
    sys.path.append(HOME_PLUGIN_PATH)

    # Add the 'PointCloudFR' plugin to the processing
    from point_cloud_fr.lidar_provider import LidarProcessingProvider
    lidar_provider = LidarProcessingProvider()
    QgsApplication.processingRegistry().addProvider(lidar_provider)
    
    
    study_area_name = study_area_path.split(os.sep)[-1].split(".")[0]
    lidar_root_path = get_lidar_dir(root_dir = destination, study_area = study_area_name)
    if download_mnt:
        final_dir = os.path.join(lidar_root_path, "MNT")
        if os.path.exists(final_dir):
            print(f"No MNT download - Directory '{final_dir}' already exists")
        else:
            print(f"Downloading MNT LiDAR data")
            tmp_dir = processing.run("PointCloudfr:download", 
                           {'INPUT': study_area_path,'DATA_TYPE':0,
                            'OUTPUT_FOLDER': lidar_root_path,
                            'MAX_DOWNLOADS':4,'MERGE_STRATEGY':0,
                            'LOAD_LAYER':False,'FORCE_DOWNLOAD':False,
                            'VERIFY_SSL':True})['OUTPUT_DIRECTORY']
            os.rename(tmp_dir, final_dir)
            
        
    if download_mns:
        final_dir = os.path.join(lidar_root_path, "MNS")
        if os.path.exists(final_dir):
            print(f"No MNS download - Directory '{final_dir}' already exists")
        else:
            print(f"Downloading MNS LiDAR data")
            tmp_dir = processing.run("PointCloudfr:download", 
                           {'INPUT': study_area_path,'DATA_TYPE':1,
                            'OUTPUT_FOLDER': lidar_root_path,
                            'MAX_DOWNLOADS':4,'MERGE_STRATEGY':0,
                            'LOAD_LAYER':False,'FORCE_DOWNLOAD':False,
                            'VERIFY_SSL':True})['OUTPUT_DIRECTORY']
            os.rename(tmp_dir, os.path.join(lidar_root_path, "MNS"))
        
    if download_points:
        final_dir = os.path.join(lidar_root_path, "Points")
        if os.path.exists(final_dir):
            print(f"No LiDAR point download - Directory '{final_dir}' already exists")
        else:
            print(f"Downloading Points LiDAR data")
            tmp_dir = processing.run("PointCloudfr:download", 
                           {'INPUT': study_area_path,'DATA_TYPE':3,
                            'OUTPUT_FOLDER': lidar_root_path,
                            'MAX_DOWNLOADS':4,'MERGE_STRATEGY':0,
                            'LOAD_LAYER':False,'FORCE_DOWNLOAD':False,
                            'VERIFY_SSL':True})['OUTPUT_DIRECTORY']
            os.rename(tmp_dir, os.path.join(lidar_root_path, "Points"))
            
    return lidar_root_path

def get_lidar_dir(root_dir, study_area):
    return os.path.join(root_dir, study_area)