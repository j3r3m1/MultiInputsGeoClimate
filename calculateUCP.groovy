"""
Uses the GeoClimate software to calculate urban canopy parameters
at grid scale

@author Jérémy Bernard, USMB, EDYTEM/Lab-STICC
"""

// Add as comment in IntelliJ
@GrabResolver(name='orbisgis', root='https://central.sonatype.com/repository/maven-snapshots')
//@GrabResolver(name='orbisgis', root='/home/bernardj/.m2/repository')
@Grab(group='org.orbisgis.geoclimate', module='geoclimate', version='1.3.0-SNAPSHOT')


import org.orbisgis.data.jdbc.JdbcDataSource
import static org.orbisgis.data.H2GIS.open
import org.orbisgis.geoclimate.Geoindicators
import groovy.io.FileType

// Path of the input buildings, input grid and output grid files
String geoclimate_input_dir = args[0]
String grid_output_path = args[1]
String dbFolder = args[2]


// Modify initial input parameters (set only LCZ calculation)
Map input_params = Geoindicators.WorkflowGeoIndicators.getParameters()
input_params["surfSuperpositions"] = ["high_vegetation": ["water_permanent", "water_intermittent", "building", "low_vegetation", "rail", "road", "impervious"]]
input_params["surfPriorities"] = ["water_permanent", "water_intermittent", "building", "high_vegetation", "low_vegetation", "rail", "road", "impervious"]
list_indicators = ["LAND_TYPE_FRACTION", "BUILDING_HEIGHT", "BUILDING_TYPE_FRACTION", 
    "FREE_EXTERNAL_FACADE_DENSITY", "BUILDING_HEIGHT_WEIGHTED", "BUILDING_SURFACE_DENSITY",
     "SEA_LAND_FRACTION", "ASPECT_RATIO", "SVF", "HEIGHT_OF_ROUGHNESS_ELEMENTS", 
     "TERRAIN_ROUGHNESS", "BUILDING_HEIGHT_DISTRIBUTION", "STREET_WIDTH", 
     "PROJECTED_FACADE_DENSITY_DIR", "BUILDING_DIRECTION", "BUILDING_NUMBER"]

// Remove existing db and Open a new H2GIS connection
File dbFolderPath = new File(dbFolder + File.separator + "GeoClimate_other_data")
if(dbFolderPath.exists()){
    dbFolderPath.deleteDir()
}
h2GIS = open(dbFolderPath.toString() + File.separator + "myH2GIS_DB;AUTO_SERVER=TRUE;TRACE_LEVEL_FILE=2;TRACE_MAX_FILE_SIZE=1")

main(h2GIS, input_params, geoclimate_input_dir, grid_output_path, list_indicators)

static void main(JdbcDataSource h2GIS, Map input_params,
                 String geoclimate_input_dir, String grid_output_path,
                 List list_indicators) {
  // Set to None all the input GeoClimate layer before to check that they exists
  // in the input geoclimate folder
  def layers_used = ["building":"", "road":"", "vegetation":"", "water":"",
   "impervious":"", "grid": ""]
  
  def dir = new File(geoclimate_input_dir)
  
  dir.traverse(types: FileType.FILES, maxDepth: 0) { file ->
    if (file.length() != 0){
      String table_name = file.name.take(file.name.lastIndexOf('.'))
      String filepath = file.absolutePath
      h2GIS.load(filepath, table_name)
      layers_used[table_name] = table_name
    }
    else{
      println(filename + " is empty")
    }
  }

  // Make the GeoClimate calculations
  String grid_output_name = Geoindicators.WorkflowGeoIndicators.rasterizeIndicators(
                            h2GIS,
                            layers_used["grid"], 
                            list_indicators,
                            input_params["surfSuperpositions"],
                            input_params["surfPriorities"],
                            layers_used["building"], 
                            layers_used["road"],
                            layers_used["vegetation"],
                            layers_used["water"],
                            layers_used["impervious"],
                            "",
                            "", 
                            "", 
                            "",
                            "")
  
  h2GIS.save(grid_output_name, grid_output_path, true)
}

h2GIS.close()
