#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Nov 20 14:10:41 2026

@author: bernardj
"""

import os
import geopandas as gpd
import pandas as pd
import glob
from GlobalVariables import OCS_ROOT_PATH, OCS_FOLDER_BASENAME, REPRESENTATIVE_DEPARTMENTS,\
    OCS_DATA_RELATIVE_PATH, OCS_METADATA_RELATIVE_PATH, OCS_COMBINATION_STATISTICS

# Gather OCS data from all departments in a single dataframe
ocs_df_list = []
for i, dp in enumerate(REPRESENTATIVE_DEPARTMENTS):
    filepath_data = glob.glob(os.path.join(OCS_ROOT_PATH, OCS_FOLDER_BASENAME.format(dp), OCS_DATA_RELATIVE_PATH))[0]
    gdf_tmp = gpd.read_file(filepath_data)[["code_cs", "code_us", "geometry"]]
    gdf_tmp["area"] = gdf_tmp.area
    ocs_df_list.append(gdf_tmp[["code_cs", "code_us", "area"]])
    # Get the nomenclature (correspondence between id and land cover)
    if i == 0:
        filepath_metadata = glob.glob(os.path.join(OCS_ROOT_PATH, OCS_FOLDER_BASENAME.format(dp), OCS_METADATA_RELATIVE_PATH))[0]
        ocs_nomenclature = pd.read_csv(filepath_metadata, header = 0,
                                       index_col = 0, sep = ";")["LIBELLE"]
df_ocs_all = pd.concat(ocs_df_list)
tot_area = df_ocs_all.area.sum()

# Count the area fraction of each combination of land cover and land use
ocs_combination_counts = (df_ocs_all.groupby([df_ocs_all.code_cs, df_ocs_all.code_us])\
    .sum() / tot_area * 100).reset_index()

# Add the OCS and US corresponding names
ocs_combination_counts["name_cs"] = ocs_combination_counts["code_cs"].copy(deep = True)
ocs_combination_counts["name_us"] = ocs_combination_counts["code_us"].copy(deep = True)
ocs_combination_counts[["name_cs", "name_us"]] = \
    ocs_combination_counts[["name_cs", "name_us"]].replace(
        to_replace = ocs_nomenclature,
        inplace = True)
    
# Save to a csv file
ocs_combination_counts.to_csv(OCS_COMBINATION_STATISTICS)