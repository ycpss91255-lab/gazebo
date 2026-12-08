// gz-launch 7 generates its WebSocket schema from message descriptors only.
// Include the file-level enum used by Image and CameraSensor. Gazebo retains
// its original descriptors and binary encoding for every transport message.
#include <google/protobuf/descriptor.h>

namespace google::protobuf
{
std::string Descriptor::DebugString() const
{
  auto schema = this->DebugStringWithOptions({});
  if (this->full_name() == "gz.msgs.Image")
  {
    if (const auto *pixelFormat = this->file()->FindEnumTypeByName("PixelFormatType"))
      schema += pixelFormat->DebugString();
  }
  return schema;
}
}
